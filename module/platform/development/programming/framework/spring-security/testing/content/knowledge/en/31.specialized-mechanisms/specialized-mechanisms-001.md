# LDAP Authentication with Isolated Test Data and Server

A test case using `@WithMockUser(username = "alice")` can receive HTTP 200 even if the LDAP server is not running, the user DN is misconfigured, the password is invalid, or mapping LDAP groups to authorities is broken. That is not a bug in `@WithMockUser`: the tool intentionally **mocks the Authentication** to test downstream layers. However, when the goal is to prove that **the application genuinely authenticates through LDAP**, you need a directory server capable of handling LDAP bind/search and a dedicated dataset for testing.

This lesson belongs to the **Specialized Mechanisms** chapter of the **SPRING_SECURITY_TESTING** module. The module serves the goal of verifying real-world authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive applications, using MockMvc, WebTestClient, `@WithMockUser`, SecurityContext, mocked JWT/OAuth2/OIDC, and allowed and denied cases. This lesson dives into the specialized case of **LDAP authentication**, where the test requirements go beyond HTTP 401/403 to include **user search, password bind, group membership mapping, and directory isolation across test runs**.

## 1. Why Do We Need a Dedicated LDAP Server for Testing?

LDAP (Lightweight Directory Access Protocol) allows an application to look up and authenticate information in a directory. A Spring Security application can use LDAP to find a user's DN and then perform a **bind** under that identity; upon success, it reads group information to build `GrantedAuthority` instances.

If you only have a mock principal, these defects can go unnoticed:

- Misconfigured LDAP URL/port; server unavailable.
- Incorrect root DN `dc=example,dc=test`, user search base, or filter `(uid={0})`.
- User exists, but an incorrect password is entered; bind must be rejected.
- The LDAP user does not belong to the editors group, yet the application accidentally grants `ROLE_EDITORS`.
- A user created in a previous test was not deleted, causing a non-existent user test to pass by accident.
- Two tests running in parallel share the same server/port/entry and overwrite each other's state.

**Principle:** The LDAP test server should reside within the lifecycle of the test suite/context, use only fake data, and never connect to a corporate LDAP, real Active Directory, or production endpoint.

| Testing level | Performs real LDAP bind/search? | Suitable for testing |
| --- | --- | --- |
| `@WithMockUser` / `user(...)` in MockMvc | **No** | Controllers, URL authorization, and business logic with a mocked identity |
| Mocking `AuthenticationManager` or `LdapAuthenticationProvider` | **No** real directory verification | How the web layer handles success/failure returned by the provider |
| Calling `LdapAuthenticationProvider.authenticate(...)` against a test server | **Yes** | User search, password bind, groups, and authorities |
| MockMvc using `httpBasic(...)` with a real LDAP provider in test | **Yes** | HTTP filters → AuthenticationManager → LDAP → authorization → controller |
| MockMvc form login with a real LDAP provider and session | **Yes** | Login endpoint, CSRF, session persistence, authorized/denied requests |
| Integration testing with LDAP infrastructure equivalent to production | **Yes** | TLS, referrals, custom schemas, LDAP HA, performance, AD compatibility |

**Recommended choice:** start with an **embedded LDAP server** for fast, reproducible, offline integration tests. Specific behaviors of Microsoft Active Directory, production OpenLDAP, TLS, or nested groups require dedicated compatibility tests against the appropriate server.

## 2. The Real Authentication Flow That Must Be Observed in Tests

In this lesson, the API has two routes:

- `GET /api/me`: requires an authenticated user, returns the username and whether the user has editor permissions.
- `POST /api/documents`: requires the `ROLE_EDITORS` authority, creates a document via `DocumentService`.

Test data:

| LDAP user | DN | Password fixture | Group | Expected authority |
| --- | --- | --- | --- | --- |
| Alice | `uid=alice,ou=people,dc=example,dc=test` | `alice-test-password` | `cn=editors,ou=groups,...` | `ROLE_EDITORS` |
| Bob | `uid=bob,ou=people,dc=example,dc=test` | `bob-test-password` | `cn=readers,ou=groups,...` | `ROLE_READERS` |
| Charlie | No entry | Any | None | Unauthenticated |

A Basic request with Alice flows through:

```mermaid
flowchart TD
    A[MockMvc HTTP Basic alice] --> B[BasicAuthenticationFilter]
    B --> C[AuthenticationManager]
    C --> D[LdapAuthenticationProvider]
    D --> E[LDAP search uid=alice]
    E --> F[Bind with Alice DN and submitted password]
    F --> G{Bind succeeded?}
    G -->|No| H[AuthenticationEntryPoint: HTTP 401]
    G -->|Yes| I[Search group membership]
    I --> J[Authorities ROLE_EDITORS]
    J --> K[SecurityFilterChain: hasRole EDITORS]
    K --> L[Controller -> DocumentService]
```

In the wrong-password branch, LDAP bind fails: the controller/service must not be called. In Bob's branch, LDAP bind **succeeds**, but `ROLE_EDITORS` is missing: that is a **403 authorization** error, not a 401 authentication error. Tests must distinguish these two branches.

## 3. Technologies and Dependencies for the Practice Exercise

The illustrative example targets **Spring Security 6.x + Spring Boot 3.x + Java 17+**, Servlet Spring MVC, JUnit 5, and Mockito. It uses **UnboundID LDAP SDK In-Memory Directory Server** running inside the test JVM without opening external services.

Gradle example:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.security:spring-security-ldap'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'com.unboundid:unboundid-ldapsdk'
}
```

If the project uses the Spring Boot BOM to manage dependency versions, let the BOM decide the managed versions; for libraries not managed by the BOM in your project's version, declare compatible versions in the actual build.

**Roles:**

- `spring-security-ldap` provides LDAP authentication/authorities integration components for Spring Security.
- `unboundid-ldapsdk` provides an embedded directory server for test fixtures.
- `spring-security-test` supports MockMvc `httpBasic()`, `csrf()`, `@WithMockUser`, and security request builders.
- `spring-boot-starter-test` provides JUnit/Mockito/MockMvc and the test context.
- LDAP data and passwords are all **fake**; no production accounts or secrets are needed.

Never run an embedded server in production; never accidentally expose the LDAP port on all network interfaces.

## 4. LDAP Fixture Data Structure (LDIF)

LDAP uses a **Distinguished Name (DN)** to locate entries. For example, the base DN is `dc=example,dc=test`, with two Organizational Units: `ou=people` and `ou=groups`.

```ldif
dn: dc=example,dc=test
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=test
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=test
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=alice,ou=people,dc=example,dc=test
objectClass: top
objectClass: inetOrgPerson
uid: alice
cn: Alice Test
sn: Test
userPassword: alice-test-password

dn: uid=bob,ou=people,dc=example,dc=test
objectClass: top
objectClass: inetOrgPerson
uid: bob
cn: Bob Test
sn: Test
userPassword: bob-test-password

dn: cn=editors,ou=groups,dc=example,dc=test
objectClass: top
objectClass: groupOfUniqueNames
cn: editors
uniqueMember: uid=alice,ou=people,dc=example,dc=test

dn: cn=readers,ou=groups,dc=example,dc=test
objectClass: top
objectClass: groupOfUniqueNames
cn: readers
uniqueMember: uid=bob,ou=people,dc=example,dc=test
```

**Key relationships:**

- Users are searched under `ou=people` with a filter such as `(uid={0})`.
- Groups live under `ou=groups`, where objectClass `groupOfUniqueNames` uses the `uniqueMember` attribute pointing to the user's **full DN**.
- If `DefaultLdapAuthoritiesPopulator` extracts roles from `cn`, converts to uppercase, and prepends `ROLE_`, the `editors` group becomes `ROLE_EDITORS` (not `ROLE_EDITOR`).
- User Alice can **bind successfully** and still lack `ROLE_READERS`, because she only belongs to editors.

This LDIF uses readable illustrative data. Plaintext passwords should only appear in **isolated test fixtures**; production must adhere to real password storage/verification mechanisms and directory policies.

## 5. Initializing the Embedded UnboundID LDAP Server and Random Port

To keep the lesson self-contained, entries can be created directly in Java instead of storing a physical `.ldif` file in the project. This approach also ensures the fixture is clearly initialized inside each test application context.

```java
import java.net.InetAddress;
import com.unboundid.ldap.sdk.Attribute;
import com.unboundid.ldap.sdk.Entry;
import com.unboundid.ldap.sdk.LDAPException;
import com.unboundid.ldap.listener.InMemoryDirectoryServer;
import com.unboundid.ldap.listener.InMemoryDirectoryServerConfig;
import com.unboundid.ldap.listener.InMemoryListenerConfig;

final class TestLdapDirectory implements AutoCloseable {
    private final InMemoryDirectoryServer server;

    TestLdapDirectory() throws Exception {
        var config = new InMemoryDirectoryServerConfig(
            "dc=example,dc=test");
        config.setListenerConfigs(
            InMemoryListenerConfig.createLDAPConfig(
                "test", InetAddress.getByName("127.0.0.1"), 0, null));
        config.addAdditionalBindCredentials(
            "cn=Directory Manager", "manager-test-password");

        server = new InMemoryDirectoryServer(config);
        server.startListening();

        add("dc=example,dc=test",
            new Attribute("objectClass", "top", "domain"),
            new Attribute("dc", "example"));

        add("ou=people,dc=example,dc=test",
            new Attribute("objectClass", "top", "organizationalUnit"),
            new Attribute("ou", "people"));

        add("ou=groups,dc=example,dc=test",
            new Attribute("objectClass", "top", "organizationalUnit"),
            new Attribute("ou", "groups"));

        add("uid=alice,ou=people,dc=example,dc=test",
            new Attribute("objectClass", "top", "inetOrgPerson"),
            new Attribute("uid", "alice"),
            new Attribute("cn", "Alice Test"),
            new Attribute("sn", "Test"),
            new Attribute("userPassword", "alice-test-password"));

        add("uid=bob,ou=people,dc=example,dc=test",
            new Attribute("objectClass", "top", "inetOrgPerson"),
            new Attribute("uid", "bob"),
            new Attribute("cn", "Bob Test"),
            new Attribute("sn", "Test"),
            new Attribute("userPassword", "bob-test-password"));

        add("cn=editors,ou=groups,dc=example,dc=test",
            new Attribute("objectClass", "top", "groupOfUniqueNames"),
            new Attribute("cn", "editors"),
            new Attribute("uniqueMember",
                "uid=alice,ou=people,dc=example,dc=test"));

        add("cn=readers,ou=groups,dc=example,dc=test",
            new Attribute("objectClass", "top", "groupOfUniqueNames"),
            new Attribute("cn", "readers"),
            new Attribute("uniqueMember",
                "uid=bob,ou=people,dc=example,dc=test"));
    }

    private void add(String dn, Attribute... attributes)
            throws LDAPException {
        server.add(new Entry(dn, attributes));
    }

    String ldapUrl() {
        return "ldap://127.0.0.1:" + server.getListenPort()
            + "/dc=example,dc=test";
    }

    @Override
    public void close() {
        server.shutDown(true);
    }
}
```

In this example:

1. `InMemoryDirectoryServerConfig` scopes data under the test base DN.
2. `InetAddress.getByName("127.0.0.1")` restricts the listener to IPv4 loopback, consistent with the URL from `ldapUrl()`; port `0` asks the OS to assign an **ephemeral port**. Explicitly specifying IPv4 avoids cases where a host picks IPv6 `::1` while the test URL connects to `127.0.0.1`.
3. `addAdditionalBindCredentials` creates a fixture admin account for search operations. This is only an internal test credential, **not user Alice/Bob**.
4. Users and groups are created under their corresponding DNs; there is no dependency on an external database or directory.
5. `close()` stops the listener to release resources after the test context closes.

LDAP SDKs have their own schema rules; when fixture loading fails due to an objectClass/attribute violation, **fix the LDIF/Entry to be valid** instead of disabling schema checks and getting false-positive green tests.

### Why Not Use a Fixed LDAP Port?

If two CI processes both use `localhost:8389`, one process might fail to bind or, worse, accidentally connect to the server started by the other process. With a random OS-assigned port, the test reads `server.getListenPort()` **after the server has started** and passes that address to Spring Security. This is far safer when running multiple tests independently or in parallel.

**Warning:** A random port does not automatically provide data isolation if multiple tests intentionally share **the same server bean**. When tests need to add or remove LDAP entries, they must have independent fixtures, unique IDs, and corresponding cleanup.

## 6. Wiring Spring Security LDAP to the Test Server

We choose the **bind authentication** model:

- Use an LDAP context source with search permissions to locate the user.
- Use `FilterBasedLdapUserSearch` with `(uid={0})` to find the exact DN.
- `BindAuthenticator` attempts to bind as the user with the provided password.
- `DefaultLdapAuthoritiesPopulator` searches for groups whose `uniqueMember` equals the user's DN and maps `cn` to an authority.
- `LdapAuthenticationProvider` combines these steps and returns an authenticated `Authentication`.

Test configuration:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.ldap.DefaultSpringSecurityContextSource;
import org.springframework.security.ldap.authentication.BindAuthenticator;
import org.springframework.security.ldap.authentication.LdapAuthenticationProvider;
import org.springframework.security.ldap.search.FilterBasedLdapUserSearch;
import org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator;

@TestConfiguration(proxyBeanMethods = false)
class EmbeddedLdapTestConfiguration {

    @Bean(destroyMethod = "close")
    TestLdapDirectory testLdapDirectory() throws Exception {
        return new TestLdapDirectory();
    }

    @Bean
    DefaultSpringSecurityContextSource ldapContextSource(
            TestLdapDirectory fixture) throws Exception {
        var source = new DefaultSpringSecurityContextSource(
            fixture.ldapUrl());
        source.setUserDn("cn=Directory Manager");
        source.setPassword("manager-test-password");
        source.afterPropertiesSet();
        return source;
    }

    @Bean
    AuthenticationProvider ldapAuthenticationProvider(
            DefaultSpringSecurityContextSource contextSource) {

        var userSearch = new FilterBasedLdapUserSearch(
            "ou=people", "(uid={0})", contextSource);

        var bind = new BindAuthenticator(contextSource);
        bind.setUserSearch(userSearch);

        var authorities = new DefaultLdapAuthoritiesPopulator(
            contextSource, "ou=groups");
        authorities.setGroupSearchFilter("(uniqueMember={0})");
        authorities.setGroupRoleAttribute("cn");
        authorities.setRolePrefix("ROLE_");
        authorities.setConvertToUpperCase(true);
        authorities.setSearchSubtree(true);

        return new LdapAuthenticationProvider(bind, authorities);
    }
}
```

In `FilterBasedLdapUserSearch`, the `{0}` substitution parameter is handled by the framework's LDAP search mechanism; **never** concatenate raw user input directly into an LDAP filter string due to LDAP injection risks.

**Distinguish full DN from relative path:** The context source URL already includes the base DN `dc=example,dc=test`. Therefore the search bases are `ou=people` and `ou=groups`, without repeating the full DN. Specifying the base twice can cause user lookup to fail even when the fixture is correct.

### Bind Authentication vs. Password Comparison

`BindAuthenticator` asks the directory to verify the password via a bind operation under the user's DN. It is **not the same** as loading `userPassword` from LDAP and calling `PasswordEncoder.matches` locally. Spring Security also supports password verification via LDAP password comparison, but that mechanism has different configuration and access permission requirements.

When the goal is to verify that real credentials are accepted by the LDAP server, the test must let `LdapAuthenticationProvider` call the server. Do not mock the provider to return a successful `Authentication` if you are testing bind behavior.

## 7. SecurityFilterChain for HTTP Basic and Form Login

The example configuration below uses the same LDAP provider for two entry points:

1. `Authorization: Basic ...` to test per-request authentication with `httpBasic()`.
2. `POST /login` with form username/password and session to test login persistence.

To make results easy to verify, the test configures form login success to return `204 No Content` and failure to return `401`; all unauthenticated API endpoints receive `401` instead of redirecting. This is the **contract of the test configuration**, not the sole default behavior of every Spring Security application.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;

@Configuration
class LdapHttpSecurity {

    @Bean
    SecurityFilterChain ldapChain(
            HttpSecurity http,
            AuthenticationProvider ldapAuthenticationProvider)
            throws Exception {

        return http
            .authenticationProvider(ldapAuthenticationProvider)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/me")
                    .authenticated()
                .requestMatchers(HttpMethod.POST, "/api/documents")
                    .hasRole("EDITORS")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(form -> form
                .loginProcessingUrl("/login")
                .successHandler((request, response, authentication) ->
                    response.setStatus(HttpStatus.NO_CONTENT.value()))
                .failureHandler((request, response, exception) ->
                    response.sendError(HttpStatus.UNAUTHORIZED.value())))
            .exceptionHandling(exception -> exception
                .authenticationEntryPoint(
                    new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED)))
            // Do not disable CSRF: both POST /login and /api/documents
            // must send a valid CSRF token in this example.
            .build();
    }
}
```

`hasRole("EDITORS")` corresponds to `ROLE_EDITORS`, matching the mapping from group `cn=editors`. If you check singular `ROLE_EDITOR`, Alice's test will fail with 403 even though LDAP bind and group search both succeeded.

### Pay Attention to AuthenticationProvider Selection

If the application context registers additional providers (in-memory, JDBC, custom), a test might receive `200` from **another provider** instead of LDAP. To prove LDAP integration, the test environment should have an explicit authentication configuration, observable evidence of group/entry results from the directory, and a wrong-password case that fails.

In projects with multiple `SecurityFilterChain` beans, verify that `/login`, `/api/me`, and `/api/documents` are matched by the right chain. If another chain intercepts the request first, 401/403 responses will not prove the LDAP component is being used.

## 8. Controller and Collaborator for MockMvc

Do not return passwords, access tokens, or raw LDAP attributes to the client. The demo endpoint only returns the principal name and an editor permission flag:

```java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record NewDocument(String title) {}
record DocumentReceipt(String id) {}

interface DocumentService {
    DocumentReceipt create(String title, String owner);
}

@RestController
@RequestMapping("/api")
class LdapDemoController {
    private final DocumentService documents;

    LdapDemoController(DocumentService documents) {
        this.documents = documents;
    }

    @GetMapping("/me")
    Map<String, Object> me(Authentication authentication) {
        boolean editor = authentication.getAuthorities().stream()
            .anyMatch(a -> a.getAuthority().equals("ROLE_EDITORS"));

        return Map.of(
            "username", authentication.getName(),
            "editor", editor
        );
    }

    @PostMapping("/documents")
    ResponseEntity<DocumentReceipt> createDocument(
            @RequestBody NewDocument input,
            Authentication authentication) {
        DocumentReceipt receipt = documents.create(
            input.title(), authentication.getName());
        return ResponseEntity.status(HttpStatus.CREATED).body(receipt);
    }
}
```

For Alice, expected `username=alice` and `editor=true`. For Bob, `username=bob` and `editor=false`.

**Important:** the controller is protected at the HTTP layer. If a request is blocked at the security filter, `DocumentService` is not invoked. If `@PreAuthorize` is also placed on the service, separate tests for method security are needed, because the controller could invoke the service proxy before the interceptor rejects the method body.

## 9. Testing Real LDAP via MockMvc HTTP Basic

Below is a sample integration test class. To avoid accidentally loading production LDAP configuration during testing, you can create a **minimal Spring Boot configuration** that only imports the security config and controller shown above:

```java
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.context.annotation.Import;

@SpringBootConfiguration
@EnableAutoConfiguration
@Import({LdapHttpSecurity.class, LdapDemoController.class})
class LdapDemoTestApplication {
}
```

`EmbeddedLdapTestConfiguration` is imported specifically into the test class to provide the embedded LDAP server and provider. The sample below uses `@MockitoBean` from Spring Framework **6.2+** (corresponding to Spring Boot **3.4+**); if your project uses an older version, replace the mock-bean annotation according to your version.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest(classes = LdapDemoTestApplication.class)
@AutoConfigureMockMvc
@Import(EmbeddedLdapTestConfiguration.class)
class LdapAuthenticationIntegrationTest {

    private static final String VALID_JSON = """
        {"title":"Quarterly report"}
        """;

    @Autowired MockMvc mvc;

    @MockitoBean DocumentService documents;

    @Test
    void aliceWithCorrectPasswordIsAuthenticatedFromLdap()
            throws Exception {
        mvc.perform(get("/api/me")
                .with(httpBasic("alice", "alice-test-password")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("alice"))
            .andExpect(jsonPath("$.editor").value(true));

        verifyNoInteractions(documents);
    }

    @Test
    void bobCanBindButIsNotAnEditor() throws Exception {
        mvc.perform(get("/api/me")
                .with(httpBasic("bob", "bob-test-password")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("bob"))
            .andExpect(jsonPath("$.editor").value(false));

        verifyNoInteractions(documents);
    }

    @Test
    void aliceWithWrongPasswordGets401() throws Exception {
        mvc.perform(get("/api/me")
                .with(httpBasic("alice", "wrong-password")))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(documents);
    }

    @Test
    void unknownUserGets401() throws Exception {
        mvc.perform(get("/api/me")
                .with(httpBasic("charlie", "whatever")))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(documents);
    }

    @Test
    void anonymousRequestGets401() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(documents);
    }
}
```

These methods reside in the same test class to reuse `mvc` and `documents`. While there should be no interactions with `DocumentService` in the GET/401 tests, `verifyNoInteractions` is an additional check; for GET `/api/me`, what matters most is **the principal value and authorities mapped from LDAP**.

### Why Does `httpBasic()` Fit This Test?

`httpBasic("alice", "...")` adds an HTTP Basic header to the request. It does **not** pre-populate an `Authentication` like `@WithMockUser`. With the real security filter chain and LDAP provider, the username/password are passed to `AuthenticationManager` and LDAP bind/search for authentication. This is the crucial difference compared to `.with(user("alice"))`.

**Limitation:** HTTP Basic does not test form login/session behavior; it only proves authentication via HTTP Basic is using the configured provider.

## 10. Verifying 403 vs. 201: Do Not Confuse Authentication with Authorization

Add tests to `LdapAuthenticationIntegrationTest` to check `POST /api/documents`, including a valid CSRF token so the request is not blocked by CSRF before authorities are evaluated.

```java
@Test
void bobIsAuthenticatedButCannotCreateDocuments() throws Exception {
    mvc.perform(post("/api/documents")
            .with(httpBasic("bob", "bob-test-password"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content(VALID_JSON))
        .andExpect(status().isForbidden());

    verifyNoInteractions(documents);
}

@Test
void aliceCanCreateDocumentWithEditorGroup() throws Exception {
    when(documents.create("Quarterly report", "alice"))
        .thenReturn(new DocumentReceipt("doc-100"));

    mvc.perform(post("/api/documents")
            .with(httpBasic("alice", "alice-test-password"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content(VALID_JSON))
        .andExpect(status().isCreated())
        .andExpect(jsonPath("$.id").value("doc-100"));

    verify(documents, times(1))
        .create("Quarterly report", "alice");
    verifyNoMoreInteractions(documents);
}

@Test
void wrongPasswordMustNeverCallDocumentService() throws Exception {
    mvc.perform(post("/api/documents")
            .with(httpBasic("alice", "bad-password"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content(VALID_JSON))
        .andExpect(status().isUnauthorized());

    verifyNoInteractions(documents);
}
```

These cases verify two distinct axes:

- **Authentication 401:** wrong password → LDAP bind fails, service is not called.
- **Authorization 403:** Bob binds successfully but only has `ROLE_READERS` and lacks `ROLE_EDITORS` → service is not called.
- **Happy path 201:** Alice binds successfully, LDAP group mapping is correct, service is called once with owner `alice`.

**Do not omit `csrf()` in the test where Bob lacks permission.** With CSRF enabled, a POST without a token also gets 403, but that is a **403 due to CSRF**, which does not prove LDAP group mapping or the editor rule.

## 11. Testing CSRF Failure as an Independent Case

A user with a valid password and `ROLE_EDITORS` can still be blocked for lacking a CSRF token. Prove this with a separate test:

```java
@Test
void validEditorWithoutCsrfGets403() throws Exception {
    mvc.perform(post("/api/documents")
            .with(httpBasic("alice", "alice-test-password"))
            .contentType(MediaType.APPLICATION_JSON)
            .content(VALID_JSON))
        .andExpect(status().isForbidden());

    verifyNoInteractions(documents);
}
```

In an application where the CSRF filter runs before authentication, this request may be rejected **even before LDAP bind**. Therefore, you should not use a missing-CSRF test as evidence that the LDAP password is valid.

When testing the **login endpoint** with CSRF enabled, always send `.with(csrf())` in both success and failure tests of `POST /login`. A login missing CSRF that returns 403 does not prove the username/password is wrong.

## 12. Form Login with LDAP and Isolated Sessions

HTTP Basic sends credentials on every request. To test form login together with `HttpSession`, send a request to `POST /login`, capture the returned session, and then send subsequent requests **without `httpBasic()` or `user()`**. That way the test proves authentication is stored and restored by the session mechanism.

Helper example inside `LdapAuthenticationIntegrationTest`:

```java
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;

private MockHttpSession login(String username, String password)
        throws Exception {
    MvcResult result = mvc.perform(post("/login")
            .with(csrf())
            .param("username", username)
            .param("password", password))
        .andExpect(status().isNoContent())
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) result.getRequest().getSession(false);
    assertNotNull(session, "Successful form login should have a session");
    return session;
}

@Test
void aliceFormLoginCanUseSessionOnNextRequest() throws Exception {
    MockHttpSession aliceSession =
        login("alice", "alice-test-password");

    // Do not provide username/password again in the second request.
    mvc.perform(get("/api/me").session(aliceSession))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("alice"))
        .andExpect(jsonPath("$.editor").value(true));
}

@Test
void wrongPasswordFormLoginGets401() throws Exception {
    mvc.perform(post("/login")
            .with(csrf())
            .param("username", "alice")
            .param("password", "wrong-password"))
        .andExpect(status().isUnauthorized());
}
```

Because the sample `SecurityFilterChain` configures the success handler to return `204` and the failure handler to return `401`, the assertions above have a clear contract. With Spring Security's default form login, **success usually redirects** and **failure usually redirects**, so the status codes will differ.

### Testing Alice/Bob with Separate Sessions

```java
@Test
void twoSessionsHoldDifferentLdapPrincipals() throws Exception {
    MockHttpSession aliceSession =
        login("alice", "alice-test-password");
    MockHttpSession bobSession =
        login("bob", "bob-test-password");

    mvc.perform(get("/api/me").session(aliceSession))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("alice"));

    mvc.perform(get("/api/me").session(bobSession))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("bob"));

    // Call Alice again after Bob: identity must not be swapped.
    mvc.perform(get("/api/me").session(aliceSession))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("alice"));
}
```

Only share a session **when intentionally testing session persistence**. Do not declare a static `MockHttpSession` across the entire suite, because a logout or a request under another identity can make subsequent tests depend on execution order.

## 13. An Isolated Server Does Not Automatically Reset Data Between Every Test

Spring Test commonly caches the `ApplicationContext` for speed. Consequently, the `TestLdapDirectory` bean is created **per application context**, not necessarily re-initialized for each `@Test`. This is completely appropriate if tests only **read** the immutable Alice/Bob fixture.

If tests create/delete users or modify group membership, you must apply one of these strategies:

| Strategy | When appropriate | What to verify |
| --- | --- | --- |
| Immutable LDIF/Entry fixture for the whole context | Many read/authentication cases | No test mutates the directory |
| Create a user with a unique UID per test | Tests adding users, changing passwords | Delete the exact DN after the test, no UID collisions |
| Reset/snapshot server before each test | Tests needing to modify many entries | Data and indexes are properly restored; do not run concurrently on the same server |
| A separate server/context for a test group | High isolation, few tests | Mutable fixtures are not unexpectedly reused |
| Dedicated OpenLDAP/AD test container | Need features not simulated by the embedded server | Isolate ports, schemas, volumes, credentials |

**Anti-pattern:**

```java
@Test
void testA_createsCharlieInLdap() { /* add uid=charlie */ }

@Test
void testB_assertsCharlieDoesNotExist() { /* depends on testA */ }
```

A test asserting "a non-existent user must receive 401" is only trustworthy if the fixture guarantees that the user has no entry **at the moment the test starts**. If data can change, create a new identity with a random/test-owned UID and perform controlled cleanup.

Do not put `@DirtiesContext` on every method as a default directory cleanup; rebuilding the context is very expensive. Use it only when state cannot be reliably reverted. Cleaning up the exact LDAP entry, session, and token fixture is usually better.

## 14. Avoiding Accidental Connections to Production LDAP or Another Test's Server

An LDAP test can **impact unintended systems** if URLs or credentials are picked up from production configuration.

Key safeguards:

1. Bind the server to the loopback address with an OS-assigned port, never exposed on a public interface.
2. `DefaultSpringSecurityContextSource` gets its URL directly from the **test fixture bean**, not from production environment variables when tests are meant to be offline.
3. DNs, usernames, and passwords use only fake namespaces such as `dc=example,dc=test`.
4. Never load LDIFs supplied by real users; personal data or production credentials have no place in test fixtures.
5. Add a canary test: if the fixture is not started (in an experimental branch), LDAP authentication must fail rather than falling back to another directory.
6. Never print passwords, bind credentials, or sensitive data to test logs.
7. When running in parallel, each server has its own port and shares no mutable data.
8. Configure appropriate LDAP connection/read timeouts so tests fail fast instead of hanging CI if the server fails to start.

Do not use an embedded LDAP server to claim that production TLS policies, certificate validation, failover, and Active Directory group membership are correct. Those characteristics require a dedicated integration environment.

## 15. MockUser Is Not Enough to Prove LDAP Bind

The following test can receive 200 **without ever calling LDAP**:

```java
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(username = "alice", roles = "EDITORS")
void mockUserOnlyTestsControllerAndAuthorization() throws Exception {
    mvc.perform(get("/api/me"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("alice"))
        .andExpect(jsonPath("$.editor").value(true));
}
```

This test is still useful for checking the controller and Spring Security once an `Authentication` already exists. However, it **does not prove**:

- Alice exists in LDAP.
- Alice can bind with `alice-test-password`.
- The `cn=editors` group data is returned by LDAP and mapped properly.
- The LDAP server was started and connected at the right URL.
- Invalid credentials are rejected.

By contrast:

```java
mvc.perform(get("/api/me")
        .with(httpBasic("alice", "wrong-password")))
    .andExpect(status().isUnauthorized());
```

When the filter chain uses the real LDAP provider, this second case goes through the password authentication flow. Do not use `.with(user("alice"))` to test passwords or group mapping.

## 16. Testing the LDAP Provider Directly for Deep Error Diagnostics

If a MockMvc test returns 401 and the root cause is hard to pinpoint, testing `LdapAuthenticationProvider` directly isolates user search and bind from the HTTP layer:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;

import static org.junit.jupiter.api.Assertions.*;

class LdapProviderAssertions {
    @Autowired AuthenticationProvider ldapAuthenticationProvider;

    @Test
    void validAliceCredentialsAreAccepted() {
        Authentication result = ldapAuthenticationProvider.authenticate(
            UsernamePasswordAuthenticationToken.unauthenticated(
                "alice", "alice-test-password"));

        assertNotNull(result);
        assertTrue(result.isAuthenticated());
        assertEquals("alice", result.getName());
        assertTrue(result.getAuthorities().stream()
            .anyMatch(a -> a.getAuthority().equals("ROLE_EDITORS")));
    }

    @Test
    void invalidCredentialsAreRejected() {
        assertThrows(AuthenticationException.class,
            () -> ldapAuthenticationProvider.authenticate(
                UsernamePasswordAuthenticationToken.unauthenticated(
                    "alice", "wrong-password")));
    }
}
```

These are **sample assertion methods**; when running them in a project, place them in a Spring Test class that imports `EmbeddedLdapTestConfiguration` (for example, inside `LdapAuthenticationIntegrationTest`), so the provider is injected from the right context. Do not instantiate a standalone provider manually and bypass the context source pointing to the fixture.

Testing the provider directly helps narrow down failures: if it fails, inspect the LDAP URL, base DN, userSearch filter, password, and group membership. If the provider succeeds while MockMvc fails, check the authentication filter, security matchers, entry point, CSRF, session, and web authorization.

## 17. Common LDAP Errors and How to Diagnose Them

| Symptom | Possible cause | Check or fix |
| --- | --- | --- |
| Both Alice and Bob receive 401 | Server not listening, wrong URL, wrong bind/search DN | Fixture port, root DN, search account, LDAP connection |
| Valid username, wrong password still gets 200 | Test accidentally uses `@WithMockUser`/`user()` or another provider | Use `httpBasic` and verify the chain's AuthenticationProvider |
| Alice binds successfully, but `editor=false` | Wrong group search base/filter, `uniqueMember` does not match user DN | Check `ou=groups`, `(uniqueMember={0})`, group attribute `cn` |
| Alice gets 403 despite belonging to editors | Mapping produces `ROLE_EDITORS`, rule expects `ROLE_EDITOR` | Verify casing, prefix, and singular/plural form |
| Bob gets 200 on the editor endpoint | Overly broad default role assignment, wrong filter chain | Test Bob with real LDAP, verify service is not called on 403 |
| POST gets 403 even though Alice is an editor | CSRF token not sent | Add `.with(csrf())` to authorization tests, test CSRF separately |
| Form login with wrong password gets 302 instead of 401 | Default failure handler redirects | Assert according to the actual flow or configure the illustrative failure handler |
| Test passes alone, fails in suite | Shared directory entries/port/session or stale context | Random port, immutable/cleaned-up fixture, separate sessions |
| CI fails due to port collision | Hardcoded LDAP port | Use port 0, read port from the started listener |
| MockMvc returns an error without hitting the provider | `@AutoConfigureMockMvc(addFilters=false)`, standalone setup, wrong chain | Enable filters, apply `springSecurity()` when building manually |
| User search fails when UID contains special characters | String concatenation into LDAP filter causes improper escaping | Use placeholders/framework LDAP filter escaping |
| Tests pass, but production AD fails | Schema differences, referrals, nested groups, TLS, or account state | Add integration tests against AD-equivalent infrastructure |

### Distinguish `uid` from `DN`

The LDAP user search receives `alice` and locates entry `uid=alice,ou=people,dc=example,dc=test`. `BindAuthenticator` uses the **discovered DN** to verify the password. Never assume the username is always the full DN, or that group membership always uses the short username value. If the group uses `uniqueMember`, the value must match the **DN**.

### Notes on Password and Account Policies

The UnboundID in-memory server may not fully simulate enterprise LDAP password policies: account lockout after repeated failures, password expiration, forced password changes, MFA, referrals, or nested groups. Treat those features as **simulation limitations**, not as verified simply because basic LDAP bind works.

## 18. Distinguishing Servlet LDAP Tests from Reactive WebFlux

The primary example uses **Servlet** with `MockMvc`, `HttpSecurity`, and `LdapAuthenticationProvider`. In WebFlux, the HTTP pipeline uses `SecurityWebFilterChain`, `ServerHttpSecurity`, and Reactive authentication interfaces.

Key distinctions:

- `WebTestClient.mutateWith(mockUser(...))` injects a mocked authentication into the Reactive context; it **does not** call LDAP.
- A Reactive authentication manager may have to coordinate LDAP I/O, which is a blocking API; do not perform blocking LDAP calls arbitrarily on the Reactor event loop.
- To test a real LDAP flow on WebFlux, you must design an appropriate integrated authentication manager (offloading blocking work to a suitable scheduler when needed), then send HTTP Basic/form credentials through WebTestClient or a live server.
- Do not copy Servlet `OncePerRequestFilter`, `HttpSecurity`, and tests into a Reactive application assuming they will protect WebFlux.

Example solely for testing **Reactive authorization after authentication**, not LDAP:

```java
WebTestClient editorClient = baseClient.mutateWith(
    mockUser("alice").roles("EDITORS"));

editorClient.get().uri("/api/me")
    .exchange()
    .expectStatus().isOk();
```

If you need to prove LDAP bind from WebFlux, the test must execute through an implementation that actually issues a bind request to the **LDAP test server**. Do not equate that test with MockUser simulation.

## 19. Test Matrix to Include in CI

| Scenario | Real LDAP bind/search? | Expected HTTP | Write service |
| --- | --- | --- | --- |
| Alice Basic with correct password | Yes | 200 on `/api/me`, editor=true | Not applicable |
| Bob Basic with correct password | Yes | 200 on `/api/me`, editor=false | Not applicable |
| Alice wrong password | Yes, bind fails | 401 | Not called |
| Charlie non-existent | Yes, user search finds no entry | 401 | Not called |
| Anonymous | No credentials | 401 via entry point | Not called |
| Bob creates document, valid CSRF | Yes, bind succeeds | 403 due to missing editors | Not called |
| Alice creates document, valid CSRF | Yes, bind succeeds | 201 | Called once |
| Alice creates document, missing CSRF | Should not be used to infer LDAP | 403 due to CSRF | Not called |
| Alice form login correct | Yes | 204 via custom handler | Not applicable |
| Alice form login wrong | Yes, bind fails | 401 via custom handler | Not applicable |
| Alice and Bob in separate sessions | Yes during login | 200, returns each correct username | Not applicable |
| `@WithMockUser("alice")` | **No** | 200 if user is attached | Only proves mock security context |

To avoid flaky suites, do not mutate the shared LDAP fixture in Basic/form login cases; tests that need to create new users or groups should have their own fixture and cleanup.

## 20. Practice Exercise and Completion Criteria

Extend the example into an API `POST /api/payroll/export` restricted to group `cn=payroll-admins`.

1. Create a fake LDAP OU and group named `payroll-admins`, add Alice to the group, and do not add Bob. Keep all data inside the isolated LDAP test server.
2. Configure Spring Security LDAP so `groupOfUniqueNames` + `uniqueMember` produces authority `ROLE_PAYROLL_ADMINS`; use `hasRole("PAYROLL_ADMINS")` to protect the endpoint.
3. Test Alice with the correct password and valid CSRF: the request succeeds, and `PayrollExportService` is called exactly once.
4. Test Bob with the correct password and valid CSRF: response 403, `PayrollExportService` is **not called**. This is an authorization case, not a password failure.
5. Test Alice with an incorrect password: response 401, service is not called.
6. Test a non-existent user: response 401, service is not called.
7. Test Alice with valid permissions but missing CSRF: response 403; explain why this test does not prove LDAP group mapping.
8. Test form login for Alice, capture the session after login, and call the endpoint using that session **without adding a mocked identity**.
9. Create a separate session for Bob and alternate calls Alice → Bob → Alice; assert the username/role is correct and never mixed up.
10. Run the tests individually, run the entire suite, and re-run in CI with a random LDAP port. If adding/deleting entries, clean up only test-owned data properly.

**Completion criteria:** ability to explain the difference between `@WithMockUser` and real LDAP authentication; start an LDAP test server with fake data and an isolated port; properly configure base DN, userSearch, bind authenticator, and group mapping; verify 200/201/401/403 alongside Mockito interactions; distinguish CSRF failures from missing permissions; and recognize the limits of embedded LDAP before concluding production compatibility.

### References

- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): LDAP bind authentication, password compare, groups, and authorities.
- [Spring Security — Servlet MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): integrating security filters with MockMvc.
- [Spring Security — MockMvc HTTP Basic and Form Login](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/request-post-processors.html): building requests with credentials or test principals.
- [UnboundID LDAP SDK — In-Memory Directory Server](https://docs.ldap.com/ldap-sdk/docs/in-memory-directory-server.html): creating a directory server, configuring listeners, adding entries, and shutting down.
- [Spring Security — Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): filter chain, AuthenticationManager, and security error handling.
