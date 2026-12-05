# `@WithUserDetails` and a Real `UserDetailsService` in the Test Context

## 1. When Do You Need `@WithUserDetails`?

`@WithMockUser` is very convenient when a test only needs a username and a mocked set of permissions. However, it creates a default principal of type `org.springframework.security.core.userdetails.User`; user data is not loaded from the application's account store or service. If a controller requires a custom principal, or if you want to use the exact authorities supplied by your project's `UserDetailsService`, `@WithMockUser` may not fully reflect the scenario.

Spring Security Test provides **`@WithUserDetails`** to obtain `UserDetails` by calling a `UserDetailsService` bean in the test's `ApplicationContext`. You specify the username; the annotation's factory calls `loadUserByUsername` and then creates a `SecurityContext` with the returned principal.

This lesson belongs to the **User Annotations** chapter in the **SPRING_SECURITY_TESTING** module. The module teaches how to verify authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive applications using `MockMvc`, `WebTestClient`, `SecurityContext`, and mocked JWT/OAuth2/OIDC identities.

After this lesson, you will be able to:

- Explain how `@WithUserDetails` looks up a user through `UserDetailsService`.
- Specify the username and service bean when the `ApplicationContext` contains multiple user services.
- Prepare test data at the right time so `loadUserByUsername` finds the account.
- Use the real principal and authorities returned by the service in MVC tests.
- Distinguish loading `UserDetails` from verifying passwords or testing the login flow.
- Choose the appropriate tool when the project uses `ReactiveUserDetailsService`, JWT, OAuth2, or OIDC.

## 2. How It Works

The annotation resides in the package:

```java
import org.springframework.security.test.context.support.WithUserDetails;
```

Minimal example:

```java
@Test
@WithUserDetails("mai")
void userDetailsIsLoadedFromService() {
    // Spring calls UserDetailsService.loadUserByUsername("mai").
}
```

When Spring Test processes the annotation, `WithUserDetailsSecurityContextFactory` retrieves the `UserDetailsService` bean from the `ApplicationContext`, invokes `loadUserByUsername(username)`, and creates a `SecurityContext` with an authenticated `Authentication`. The principal is the exact `UserDetails` object returned by the service; authorities are taken from that object as well.

```mermaid
flowchart TD
    A["@WithUserDetails('mai')"] --> B["WithUserDetailsSecurityContextFactory"]
    B --> C["UserDetailsService in ApplicationContext"]
    C --> D["loadUserByUsername('mai')"]
    D --> E["UserDetails returned by application"]
    E --> F["Authenticated Authentication"]
    F --> G["Test SecurityContext"]
    G --> H["MockMvc / code under test"]
```

Key differences:

| Aspect | `@WithMockUser` | `@WithUserDetails` |
| --- | --- | --- |
| Username source | Annotation attribute | Argument passed to `loadUserByUsername` |
| Principal source | Default `User` principal created by Spring Security Test | `UserDetails` object returned by the service |
| Authorities source | Annotation's `roles` or `authorities` | `UserDetails.getAuthorities()` |
| Requires `UserDetailsService` bean | No | Yes |
| Can use custom principal | Not directly | Yes, if the service returns a custom `UserDetails` type |
| Checks login password | No | No |

### Annotation Attributes

| Attribute | Purpose |
| --- | --- |
| `value` | Username to load; defaults to `"user"` |
| `userDetailsServiceBeanName` | Name of the `UserDetailsService` bean to use; defaults to empty string so Spring looks up a matching bean |
| `setupBefore` | Chooses when to create the `SecurityContext`; defaults to `TestExecutionEvent.TEST_METHOD` |

Equivalent ways to specify the username:

```java
@WithUserDetails("mai")
@WithUserDetails(value = "mai")
```

`@WithUserDetails` uses the `value` attribute to specify the username; do not confuse it with `@WithMockUser`'s `username`. If `userDetailsServiceBeanName` is omitted, the `ApplicationContext` must contain a single unambiguous `UserDetailsService` bean. If multiple services exist, specify the bean name explicitly.

## 3. Conditions for the Service to Work in the Test Context

For the annotation to load a user, the following conditions must hold:

1. The test runs with Spring Test and the `ApplicationContext` has been initialized.
2. The `ApplicationContext` contains a bean implementing `UserDetailsService`.
3. The selected bean can access the user data at the moment the annotation is processed.
4. `loadUserByUsername(username)` returns a valid `UserDetails`.
5. The returned authorities match the endpoint's authorization policy.

If the service does not exist, cannot be resolved, or cannot find the username, the failure occurs while Spring sets up the security context **before the test method body runs**. That is a fixture/test-initialization failure, not an HTTP `401` response from an endpoint.

### Selecting the Right Bean When Multiple `UserDetailsService` Beans Exist

Suppose a project has two services:

```java
@Service("employeeDetailsService")
class EmployeeDetailsService implements UserDetailsService {
    // Loads internal users.
}

@Service("partnerDetailsService")
class PartnerDetailsService implements UserDetailsService {
    // Loads partner accounts.
}
```

In that case, specify the bean explicitly:

```java
@Test
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "employeeDetailsService"
)
void employeeIsLoadedFromEmployeeDirectory() {
    // Uses employeeDetailsService instead of mistakenly picking partnerDetailsService.
}
```

The supplied name must match the bean name registered in Spring. If the service is declared via `@Bean`, the default name is typically the `@Bean` method name; if using `@Service("...")`, use the exact specified name.

## 4. Example: `UserDetailsService` Loading Accounts from a Repository

Suppose a report management application has an accounts table. An account stores a username, an encoded password, an enabled status, and authorities.

### 4.1. Repository and Data Model

```java
// Account.java (illustrative model)
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "accounts")
class Account {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String username;

    @Column(nullable = false)
    private String passwordHash;

    @Column(nullable = false)
    private boolean enabled;

    @ElementCollection
    @CollectionTable(
        name = "account_authorities",
        joinColumns = @JoinColumn(name = "account_id")
    )
    @Column(name = "authority")
    private Set<String> authorities = new HashSet<>();

    protected Account() {}

    Account(String username, String passwordHash,
            boolean enabled, Set<String> authorities) {
        this.username = username;
        this.passwordHash = passwordHash;
        this.enabled = enabled;
        this.authorities = new HashSet<>(authorities);
    }

    String getUsername() { return username; }
    String getPasswordHash() { return passwordHash; }
    boolean isEnabled() { return enabled; }
    Set<String> getAuthorities() { return authorities; }
}
```

```java
// AccountRepository.java
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

interface AccountRepository extends JpaRepository<Account, Long> {
    Optional<Account> findByUsername(String username);
}
```

The model above is merely an example to illustrate the service querying data. A real project may use a different schema, role relationships, or repository; the important thing is that the service returns the proper `UserDetails`.

### 4.2. Implementing `UserDetailsService`

```java
// AccountDetailsService.java
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;
import org.springframework.stereotype.Service;

@Service("accountDetailsService")
class AccountDetailsService implements UserDetailsService {

    private final AccountRepository accountRepository;

    AccountDetailsService(AccountRepository accountRepository) {
        this.accountRepository = accountRepository;
    }

    @Override
    public UserDetails loadUserByUsername(String username) {
        Account account = accountRepository.findByUsername(username)
                .orElseThrow(() ->
                        new UsernameNotFoundException("Account not found"));

        return User.withUsername(account.getUsername())
                .password(account.getPasswordHash())
                .authorities(account.getAuthorities().toArray(String[]::new))
                .disabled(!account.isEnabled())
                .build();
    }
}
```

This service is a real bean in the Spring context and actually calls the repository. It returns Spring Security's `UserDetails`; if the project has its own principal such as `AccountPrincipal`, the service can return that type as long as it implements `UserDetails`.

The example above assumes stored data already holds full authority strings such as `report:read`, `report:approve`, or `ROLE_ADMIN`. If the database only stores role `ADMIN`, the service must map the role to `ROLE_ADMIN` consistently with the security policy. `@WithUserDetails` does not automatically add prefixes to what the service returns.

## 5. Spring Boot Test Example with a Real Repository

This is the most fitting scenario when you want to verify that the service loads accounts from data in the test context. We use `@SpringBootTest` to load application configuration, `@AutoConfigureMockMvc` for HTTP testing, and `@Transactional` so fixture data is rolled back when the test finishes.

### 5.1. Controller and Policy

```java
// ReportController.java
import java.util.Map;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReportController {

    @GetMapping("/reports")
    Map<String, String> reports(
            @AuthenticationPrincipal UserDetails principal) {
        return Map.of("username", principal.getUsername());
    }
}
```

```java
// SecurityConfig.java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain applicationFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/reports")
                    .hasAuthority("report:read")
                .anyRequest().denyAll()
        );
        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

### 5.2. Test Class

```java
// ReportAccessIntegrationTest.java
import java.util.Set;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.security.test.context.support.WithUserDetails;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Transactional
@WithMockUser(username = "default-user", roles = "USER")
class ReportAccessIntegrationTest {

    @Autowired
    AccountRepository accountRepository;

    @Autowired
    MockMvc mockMvc;

    @BeforeEach
    void createUsers() {
        accountRepository.saveAndFlush(new Account(
                "mai",
                "{noop}fixture-password",
                true,
                Set.of("report:read")
        ));
        accountRepository.saveAndFlush(new Account(
                "khoa",
                "{noop}fixture-password",
                true,
                Set.of("report:write")
        ));
    }

    @Test
    @WithUserDetails(
        value = "mai",
        userDetailsServiceBeanName = "accountDetailsService",
        setupBefore = TestExecutionEvent.TEST_EXECUTION
    )
    void accountDetailsServiceLoadsReaderFromRepository() throws Exception {
        Authentication authentication = SecurityContextHolder.getContext()
                .getAuthentication();

        assertThat(authentication.getName()).isEqualTo("mai");
        assertThat(authentication.getPrincipal())
                .isInstanceOf(UserDetails.class);
        assertThat(authentication.getAuthorities())
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("report:read");

        mockMvc.perform(get("/reports"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.username").value("mai"));
    }

    @Test
    @WithUserDetails(
        value = "khoa",
        userDetailsServiceBeanName = "accountDetailsService",
        setupBefore = TestExecutionEvent.TEST_EXECUTION
    )
    void loadedUserWithoutReadAuthorityIsForbidden() throws Exception {
        mockMvc.perform(get("/reports"))
                .andExpect(status().isForbidden());
    }
}
```

In this example, `@WithMockUser` on the class provides a default for methods lacking their own annotation. The two test methods use `@WithUserDetails`, so they **override** that default with the principal loaded from `AccountDetailsService`.

### 5.3. Why Set `setupBefore = TEST_EXECUTION`?

By default, `@WithUserDetails` sets up the context on the `TEST_METHOD` event, which runs before JUnit's `@BeforeEach` phase. Yet this example creates accounts inside `@BeforeEach`; with the default, the service could look up the username before the fixture is saved.

Setting:

```java
setupBefore = TestExecutionEvent.TEST_EXECUTION
```

causes Spring to set up the `SecurityContext` after `@BeforeEach`, right before the test method body executes. Then `AccountDetailsService.loadUserByUsername` sees the accounts just created within the test transaction.

An alternative is preparing data before the `TEST_METHOD` event, such as via properly timed SQL scripts or pre-existing seed data. When using `@Sql`, verify listener and transaction ordering in your project; do not assume every fixture is created before `@WithUserDetails` runs.

With `@Transactional` on the test, fixture data is normally rolled back when the test finishes. `saveAndFlush` flushes data to the database before the service queries it. If your tests use a different transaction manager, database, or execution flow, adjust how data is seeded so the service actually sees the account.

## 6. Custom Principals Are Preserved

An important benefit of `@WithUserDetails` is that the service can return a custom principal instead of `org.springframework.security.core.userdetails.User`. Example:

```java
public final class AccountPrincipal implements UserDetails {

    private final Long accountId;
    private final String username;
    private final String password;
    private final Collection<? extends GrantedAuthority> authorities;

    public AccountPrincipal(
            Long accountId,
            String username,
            String password,
            Collection<? extends GrantedAuthority> authorities) {
        this.accountId = accountId;
        this.username = username;
        this.password = password;
        this.authorities = authorities;
    }

    public Long getAccountId() {
        return accountId;
    }

    @Override public String getUsername() { return username; }
    @Override public String getPassword() { return password; }
    @Override public Collection<? extends GrantedAuthority> getAuthorities() {
        return authorities;
    }
    @Override public boolean isAccountNonExpired() { return true; }
    @Override public boolean isAccountNonLocked() { return true; }
    @Override public boolean isCredentialsNonExpired() { return true; }
    @Override public boolean isEnabled() { return true; }
}
```

If `AccountDetailsService.loadUserByUsername` returns `AccountPrincipal`, a test can verify:

```java
@Test
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "accountDetailsService",
    setupBefore = TestExecutionEvent.TEST_EXECUTION
)
void customPrincipalIsAvailable() {
    Object principal = SecurityContextHolder.getContext()
            .getAuthentication()
            .getPrincipal();

    assertThat(principal).isInstanceOf(AccountPrincipal.class);
    AccountPrincipal account = (AccountPrincipal) principal;
    assertThat(account.getAccountId()).isNotNull();
    assertThat(account.getUsername()).isEqualTo("mai");
}
```

This fits nicely if a controller uses:

```java
@GetMapping("/my-account")
String myAccount(@AuthenticationPrincipal AccountPrincipal principal) {
    return principal.getAccountId().toString();
}
```

With `@WithMockUser`, the default principal is not `AccountPrincipal`; casting may fail or `@AuthenticationPrincipal` will not receive the expected type. `@WithUserDetails` lets the test use the exact principal type produced by your application's service.

## 7. What `@WithUserDetails` Does Not Test

`@WithUserDetails` invokes `UserDetailsService`, yet it **does not execute the authentication flow** through `AuthenticationManager`. It does not invoke `AuthenticationProvider` to check passwords, does not verify whether a user-entered password matches a hash, and does not prove that HTTP Basic or form login works.

| Aspect | Tested by `@WithUserDetails`? | Appropriate Way to Test |
| --- | --- | --- |
| Service finds the username | Yes | `@WithUserDetails` |
| Service returns the expected principal type | Yes | Assertion on `Authentication.getPrincipal()` |
| Authorities returned by the service | Yes | Assertions on `getAuthorities()` and HTTP requests |
| Controller uses a custom principal | Yes | `@WithUserDetails` + `MockMvc` |
| Password verified via `PasswordEncoder` | No | Execute the authentication flow or write login tests |
| Disabled account rejected during login | Not sufficient | Test the real `AuthenticationManager`/provider |
| JWT decoded and signature verified | No | Test Resource Server / `JwtDecoder` |
| OAuth2/OIDC performs authorization code flow | No | Dedicated OAuth2/OIDC integration tests or mocks |

Although `UserDetails` may contain a password hash and an enabled flag, creating an authentication from that object via an annotation is not equivalent to logging in. To verify that disabled or locked accounts are rejected, run through the real authentication provider and assert on its outcome.

## 8. When the Username Does Not Exist or the Service Fails

If `loadUserByUsername` throws `UsernameNotFoundException`, security context setup fails before the test method runs. Example:

```java
@Test
@WithUserDetails("nonexistent-username")
void missingUser() {
    // The test body typically never executes because annotation setup fails.
}
```

Do not use this pattern as a normal assertion to test HTTP `401`. A user lookup error during setup is not an HTTP request sent to an endpoint. To test how an endpoint behaves when an identity does not exist or login fails, send a request through the authentication mechanism and inspect the HTTP response.

Other reasons setup can fail:

- No `UserDetailsService` bean exists in the test context.
- Multiple matching beans exist, yet `userDetailsServiceBeanName` was omitted.
- The bean name does not match the annotation.
- The repository was not seeded before setup ran.
- The service depends on a component not configured in the test context.
- The service returns `null` or invalid `UserDetails` data.

When encountering an error, read the stack trace at `beforeTestMethod` or `beforeTestExecution` and determine whether the failure lies in bean resolution, user lookup, or authentication creation.

## 9. Using in `@WebMvcTest` and Test Slices

`@WebMvcTest` loads only a slice of the `ApplicationContext` for MVC testing. It does not automatically load all services, repositories, and data configuration like `@SpringBootTest`. Therefore, `@WithUserDetails` may fail to find `UserDetailsService` if that bean is outside the slice.

Several options exist depending on your goal:

| Approach | When Suitable |
| --- | --- |
| Use `@SpringBootTest` | Want to load real services, repositories, and security config together |
| `@Import(AccountDetailsService.class)` | Want to pull a specific service into the MVC slice |
| Mock the service's repository dependency | Want to test the real service without a real database |
| Configure `@TestConfiguration` providing a `UserDetailsService` | Want full control over principal data in a slice test |

For example, if you want to keep the real `AccountDetailsService` without using a database, you can import the service and provide a mock repository:

```java
@WebMvcTest(ReportController.class)
@Import({ReportSecurityConfig.class, AccountDetailsService.class})
class ReportControllerSliceTest {
    @MockBean
    AccountRepository accountRepository;

    // Stub accountRepository.findByUsername("mai") to return an Account fixture.
}
```

In that case, `UserDetailsService` remains the real implementation while the repository is replaced with a mock. Ensure the service bean is registered with the name `accountDetailsService` so the annotation selects it properly.

If the goal is to verify real repository queries, entity mapping, and database-backed authorities, using `@SpringBootTest` with a test database is usually more appropriate.

## 10. Class-Level and Method-Level Usage

`@WithUserDetails` can be placed on a class so multiple tests share the same user:

```java
@SpringBootTest
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "accountDetailsService"
)
class ReportServiceSecurityTest {

    @Test
    void defaultUserCanRead() {
        // Uses the mai principal from the service.
    }

    @Test
    @WithMockUser(username = "admin", roles = "ADMIN")
    void methodOverridesWithMockUser() {
        // Uses the default User principal from @WithMockUser.
    }

    @Test
    @WithUserDetails(
        value = "khoa",
        userDetailsServiceBeanName = "accountDetailsService"
    )
    void methodOverridesWithAnotherUser() {
        // Loads the khoa principal from the service.
    }
}
```

Method-level annotations override class-level annotations. If the class uses `@WithUserDetails("mai")` while a method uses `@WithMockUser`, that method does not call the service to load `mai`; it uses the mock principal. Similarly, `@WithAnonymousUser` on a method overrides the class-level identity.

If fixtures are created only in `@BeforeEach`, consider setting `setupBefore = TestExecutionEvent.TEST_EXECUTION` on the class-level annotation so data is ready before the service is invoked. If fixtures already exist beforehand, the `TEST_METHOD` default is usually appropriate.

## 11. Context Setup Timing

`setupBefore` lets you choose when the factory executes:

```java
import org.springframework.security.test.context.support.TestExecutionEvent;

@Test
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "accountDetailsService",
    setupBefore = TestExecutionEvent.TEST_EXECUTION
)
void userIsLoadedAfterBeforeEach() {
    // @BeforeEach has prepared the data before loadUserByUsername runs.
}
```

| Value | Timing | When to Use |
| --- | --- | --- |
| `TEST_METHOD` | Before JUnit's `@BeforeEach` phase | Users already exist in the database/context |
| `TEST_EXECUTION` | After `@BeforeEach`, right before the test body | Fixtures are created inside `@BeforeEach` |

Changing the timing does not change the principal source or permissions; it only changes **when** the service is called. If the service reads data from a transaction, ensure the transaction and fixtures are established in the desired order.

## 12. Reactive Stack and the Limits of Synchronous `UserDetailsService`

In WebFlux, Spring Security uses the Reactor Context to carry `SecurityContext`; Spring Security Test includes a listener supporting security annotations in reactive tests. However, `@WithUserDetails` is designed around the synchronous **`UserDetailsService`** interface, whose method returns `UserDetails` directly.

If an application only provides `ReactiveUserDetailsService` (returning `Mono<UserDetails>`) and has no synchronous `UserDetailsService` bean, `@WithUserDetails` cannot invoke that reactive service on its own. Do not build a synchronous adapter that blocks a reactive pipeline merely to make the annotation work.

For WebFlux, you can choose:

- Use `@WithMockUser` when only a simple identity and authorities are needed; the reactive listener places the context into the Reactor Context.
- Use `WebTestClient` with `SecurityMockServerConfigurers.mockUser(...)` to attach `UserDetails`/authorities per request.
- Use `mockJwt()` when the endpoint expects a JWT principal.
- Write a dedicated reactive test fixture or helper that constructs a `SecurityContext` from `ReactiveUserDetailsService` if your goal is testing the real reactive service.

`WebTestClient` skeleton example:

```java
@WebFluxTest(ReactiveReportController.class)
@Import(ReactiveReportSecurityConfig.class)
class ReactiveReportSecurityTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void readerCanAccessWithMockUserConfigurer() {
        webTestClient
            .mutateWith(mockUser("mai").authorities(
                    new SimpleGrantedAuthority("report:read")
            ))
            .get()
            .uri("/reports")
            .exchange()
            .expectStatus().isOk();
    }
}
```

This is an illustrative skeleton: the controller, security chain, and client integration must be provided by the project. It mocks a user for the request; to test loading users from a reactive repository, test `ReactiveUserDetailsService` and how the application builds reactive authentication separately.

## 13. Common Errors and How to Handle Them

| Symptom | Cause | How to Handle |
| --- | --- | --- |
| Test fails before entering the method body | Service cannot find username or bean | Check stack trace, beans, and fixtures |
| `NoUniqueBeanDefinitionException` | Multiple matching `UserDetailsService` beans | Specify `userDetailsServiceBeanName` |
| Service bean not found in `@WebMvcTest` | MVC slice does not load services | Import the service or use `@SpringBootTest` |
| Username is in the database yet test cannot find it | Fixture created after annotation ran | Use `TEST_EXECUTION` if created in `@BeforeEach` |
| Authorities in test differ from database | Service maps roles/permissions differently than expected | Assert `getAuthorities()` after loading |
| Controller does not receive custom principal | Service returns a type other than what controller expects | Have service return the custom `UserDetails` or update controller |
| Assuming annotation checked the password | Factory builds authentication directly from `UserDetails` | Test `AuthenticationManager`/provider separately |
| Disabled user still appears authenticated in test | Annotation skips the full authentication pipeline | Test login and account status through the provider |
| Using `@WithUserDetails` with a reactive-only service | Annotation requires synchronous `UserDetailsService` | Use reactive test helpers or a custom fixture |
| Method still uses class-level default user | Method annotation missing or not processed by Spring Test | Check annotations and `SpringExtension` |

When debugging, distinguish three stages: **Spring resolving the bean**, **the service loading `UserDetails`**, and **the HTTP filter chain evaluating authorities**. Failures in the first two stages occur during test preparation; failures in the final stage typically show up via HTTP status codes.

## 14. Practice Exercise

Given a document management application:

- `AccountDetailsService` loads users from `AccountRepository`.
- `GET /documents` requires `document:read`.
- `POST /documents/publish` requires `document:publish` and CSRF.
- The controller accepts an `AccountPrincipal` with an extra `accountId` field.

Complete the following:

1. Write `@Service("accountDetailsService")` implementing `UserDetailsService` that loads username and authorities from the repository.
2. Use `@SpringBootTest`, `@AutoConfigureMockMvc`, and `@WithUserDetails(value = "mai", userDetailsServiceBeanName = "accountDetailsService")` to confirm the principal is genuinely an `AccountPrincipal`.
3. If `mai`'s data is created inside `@BeforeEach`, change `setupBefore` to `TEST_EXECUTION` and explain listener ordering.
4. Create user `khoa` with only `document:publish`; verify reading documents is denied while publishing with CSRF is permitted.
5. Add a method annotated with `@WithMockUser` in a class using `@WithUserDetails`; confirm the method annotation overrides the service-loaded principal.
6. Create a test with a nonexistent username and observe the failure during context setup; distinguish it from HTTP `401`.
7. Write a separate login test verifying that wrong passwords or disabled accounts are rejected by `AuthenticationManager`/provider.

**Self-check question:** If `@WithUserDetails("mai")` runs and passes, can you conclude that `mai`'s password is valid? **No.** The result only proves the service loaded `UserDetails` for that username and Spring Test built a security context from the returned object. Password verification belongs to a separate authentication flow.

## 15. Takeaway

`@WithUserDetails` calls `UserDetailsService.loadUserByUsername` in the test `ApplicationContext` to retrieve the real principal and authorities returned by the service. Specify `userDetailsServiceBeanName` when multiple services exist; use `setupBefore = TEST_EXECUTION` when fixtures are created in `@BeforeEach`. The annotation is well suited for testing principal mapping and permissions in `MockMvc`, yet **does not verify passwords or run `AuthenticationManager`**. For applications with only a `ReactiveUserDetailsService`, use appropriate reactive testing mechanisms rather than expecting a synchronous annotation to invoke a reactive service.
