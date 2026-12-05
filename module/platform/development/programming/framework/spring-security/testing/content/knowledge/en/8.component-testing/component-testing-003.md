# UserDetailsService with Existing, Missing, or Disabled Accounts

## 1. Context and Objectives

A username-and-password login feature typically has at least three cases to distinguish:

1. **Existing, active account:** the system loads the right user to verify the password and authorities.
2. **Non-existent account:** the system finds no user and must reject authentication without leaking sensitive information.
3. **Disabled account:** the account record still exists, yet the user is not allowed to log in.

In Spring Security, `UserDetailsService` is responsible for **looking up user details**. It is not the component that directly matches passwords or produces HTTP status codes. Keeping that boundary clear helps you write tests at the right layer and pinpoint the exact cause when login fails.

This lesson belongs to the **Component Testing** chapter of the **SPRING_SECURITY_TESTING** module. The module's scope covers verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC mechanisms. Here, the focus is account lookup via `UserDetailsService`, combined with real authentication testing via `DaoAuthenticationProvider`, and then connecting to HTTP.

After this lesson, you will know how to:

- Test `loadUserByUsername(...)` for existing, missing, and disabled accounts.
- Distinguish `UsernameNotFoundException` at the lookup layer from `BadCredentialsException` at the authentication layer.
- Explain why a disabled account can still be returned by `UserDetailsService` while being rejected by `DaoAuthenticationProvider`.
- Use JUnit 5, Mockito, and AssertJ to test a custom `UserDetailsService` without a real database.
- Use `InMemoryUserDetailsManager` and a real `PasswordEncoder` to verify the login flow, then check HTTP responses in `MockMvc` or `WebTestClient`.

## 2. Responsibility Boundary of UserDetailsService

The `org.springframework.security.core.userdetails.UserDetailsService` interface has one method:

~~~java
public interface UserDetailsService {
    UserDetails loadUserByUsername(String username)
            throws UsernameNotFoundException;
}
~~~

On success, the method returns a `UserDetails` describing the found account. Security-relevant properties include:

| Property / Method | Meaning | What to Test |
| --- | --- | --- |
| `getUsername()` | Login username of the account | Correct record was loaded |
| `getPassword()` | One-way encoded password, when password authentication is used | Reads the stored hash correctly; never returns a raw password |
| `getAuthorities()` | List of `GrantedAuthority` permissions | Roles/authorities are neither missing, excessive, nor mapped incorrectly |
| `isEnabled()` | Whether the account is enabled | Disabled account returns `false` |
| `isAccountNonLocked()` | Whether the account is unlocked | Locked account returns `false` |
| `isAccountNonExpired()` | Whether the account has not expired | Returns the right account expiration state |
| `isCredentialsNonExpired()` | Whether credentials have not expired | Accurately reflects credential expiration state |

The `username` input is a lookup key, not proof of successful authentication. `UserDetailsService` itself **does not receive the raw password as a parameter**, so it cannot decide whether the password entered by the user is right or wrong.

### Username/Password Authentication Flow

~~~mermaid
flowchart TD
    A["Login request: username + password"] --> B["Filter creates unauthenticated UsernamePasswordAuthenticationToken"]
    B --> C["AuthenticationManager / ProviderManager"]
    C --> D["DaoAuthenticationProvider"]
    D --> E["UserDetailsService.loadUserByUsername(username)"]
    E --> F{"Account exists?"}
    F -- "No" --> G["Throw UsernameNotFoundException"]
    G --> H["Usually masked as BadCredentialsException"]
    F -- "Yes" --> I["Return UserDetails with account status"]
    I --> J{"enabled, unlocked, non-expired?"}
    J -- "No" --> K["Throw status exception, e.g. DisabledException"]
    J -- "Yes" --> L{"PasswordEncoder.matches?"}
    L -- "No" --> H
    L -- "Yes" --> M["Return authenticated Authentication with authorities"]
    M --> N["Filter and SecurityContext continue HTTP processing"]
~~~

This is the typical `DaoAuthenticationProvider` flow for a Servlet application. The diagram highlights the primary status checks; credential expiration checks can also fail authentication. Applications using custom providers or other authentication mechanisms may follow different paths.

**Common misconception:** `UserDetailsService` should return a `UserDetails` for a disabled account with `isEnabled() == false`. It does not need to throw `DisabledException` itself; rejecting based on account status is normally performed by `DaoAuthenticationProvider` after loading the user.

## 3. Expected Behavior Matrix

A scenario must be observed across two distinct layers: **account lookup** and **credential authentication**.

| Scenario | Calling UserDetailsService Directly | Logging In via DaoAuthenticationProvider |
| --- | --- | --- |
| `lan` exists, enabled, correct password | Returns `UserDetails` with `isEnabled() == true` and right authorities | Returns authenticated `Authentication` |
| `lan` exists, enabled, wrong password | Still returns `UserDetails`; lookup layer does not check passwords | Throws `BadCredentialsException` |
| `unknown` does not exist | Throws `UsernameNotFoundException` | Throws `BadCredentialsException` by default |
| `disabled` exists but is disabled | Returns `UserDetails` with `isEnabled() == false` | Throws `DisabledException` |
| Locked account | Returns `UserDetails` with `isAccountNonLocked() == false` | Throws `LockedException` |
| Expired account | Returns `UserDetails` with `isAccountNonExpired() == false` | Throws `AccountExpiredException` |

`DaoAuthenticationProvider` enables `hideUserNotFoundExceptions` by default, so missing-user errors are masked as `BadCredentialsException`. This avoids exposing an easily distinguishable signal between "username does not exist" and "wrong password". Keep in mind that other signals, such as response timing or HTTP response bodies, must also be considered when designing login.

## 4. Custom UserDetailsService Example

Suppose an account table stores the username, hashed password, `enabled` flag, `locked` flag, and a list of authorities. The following component reads a record from a repository and maps it to `UserDetails`.

~~~java
import java.util.List;
import java.util.Optional;

import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;
import org.springframework.stereotype.Service;

record AccountRecord(
        String username,
        String passwordHash,
        boolean enabled,
        boolean locked,
        List<String> authorities) {
}

interface AccountRepository {
    Optional<AccountRecord> findByUsername(String username);
}

@Service
class AccountUserDetailsService implements UserDetailsService {

    private final AccountRepository repository;

    AccountUserDetailsService(AccountRepository repository) {
        this.repository = repository;
    }

    @Override
    public UserDetails loadUserByUsername(String username) {
        AccountRecord account = repository.findByUsername(username)
                .orElseThrow(() ->
                        new UsernameNotFoundException("Account not found"));

        return User.withUsername(account.username())
                .password(account.passwordHash())
                .authorities(account.authorities().toArray(String[]::new))
                .disabled(!account.enabled())
                .accountLocked(account.locked())
                .build();
    }
}
~~~

This is a simplified Java example: a real application requires an `AccountRepository` implementation and corresponding storage. `authorities` are authority strings verified in the data store, such as `ROLE_READER`; never read authorities directly from login input. `passwordHash` must be stored using an encoder matching the application's `PasswordEncoder`, never as a raw password.

For username `lan` with `enabled=true`, the method returns a properly populated `UserDetails`. For `unknown`, the repository returns `Optional.empty()` and the service throws `UsernameNotFoundException`. For `disabled` with `enabled=false`, the service still returns a valid `UserDetails` object marked as not allowed to authenticate.

**Do not put password verification logic or write to SecurityContext inside this service.** Those responsibilities belong to other components in the security chain.

## 5. Testing All Three States with JUnit 5, Mockito, and AssertJ

At the component layer, we can mock the repository to verify the exact mapping from stored records to `UserDetails`. This lets the tests run independently of any database, HTTP filter, or session state.

The next example uses the same `AccountRecord`, `AccountRepository`, and `AccountUserDetailsService` classes from Section 4; place the test class in the same package to access the package-private types.

~~~java
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class AccountUserDetailsServiceTest {

    private AccountRepository repository;
    private UserDetailsService service;

    @BeforeEach
    void setUp() {
        repository = mock(AccountRepository.class);
        service = new AccountUserDetailsService(repository);
    }

    @Test
    void existingEnabledAccountReturnsUserDetailsWithCorrectAuthorities() {
        when(repository.findByUsername("lan")).thenReturn(Optional.of(
                new AccountRecord(
                        "lan", "stored-hash", true, false,
                        List.of("ROLE_READER"))));

        UserDetails result = service.loadUserByUsername("lan");

        assertThat(result.getUsername()).isEqualTo("lan");
        assertThat(result.getPassword()).isEqualTo("stored-hash");
        assertThat(result.isEnabled()).isTrue();
        assertThat(result.isAccountNonLocked()).isTrue();
        assertThat(result.getAuthorities())
                .extracting(authority -> authority.getAuthority())
                .containsExactly("ROLE_READER");
        verify(repository).findByUsername("lan");
    }

    @Test
    void missingAccountThrowsUsernameNotFoundException() {
        when(repository.findByUsername("unknown"))
                .thenReturn(Optional.empty());

        assertThatThrownBy(() -> service.loadUserByUsername("unknown"))
                .isInstanceOf(UsernameNotFoundException.class);

        verify(repository).findByUsername("unknown");
    }

    @Test
    void disabledAccountIsLoadedWithEnabledFlagFalse() {
        when(repository.findByUsername("disabled")).thenReturn(Optional.of(
                new AccountRecord(
                        "disabled", "stored-hash", false, false,
                        List.of("ROLE_READER"))));

        UserDetails result = service.loadUserByUsername("disabled");

        assertThat(result.getUsername()).isEqualTo("disabled");
        assertThat(result.isEnabled()).isFalse();
        assertThat(result.isAccountNonLocked()).isTrue();
        verify(repository).findByUsername("disabled");
    }
}
~~~

### Why Are These Assertions Valuable?

**Existing account:** Merely asserting `result != null` is not enough. A service could return the right username with the wrong password hash, flip `enabled`, or grant extra authorities. The test verifies identity, authentication data, and authorities together.

**Non-existent account:** The service must signal clearly with `UsernameNotFoundException`. Never return `null` or synthesize a default user to fill the gap, as either behavior can distort the authentication chain.

**Disabled account:** The test asserts that the service **still loads the account** and preserves `enabled=false`. If a test expects the service itself to throw `DisabledException`, it conflates lookup responsibility with provider status-checking responsibility.

The `"stored-hash"` string here is dummy data for testing field mapping, not for password verification. This test **does not prove** that BCrypt, `PasswordEncoder.matches(...)`, or HTTP login works.

## 6. Verifying from UserDetailsService to DaoAuthenticationProvider

The next layer exercises `UserDetailsService` inside a real provider. `InMemoryUserDetailsManager` is convenient for this purpose because it avoids database dependencies while still letting `DaoAuthenticationProvider` load users, check status, and match BCrypt passwords.

Common dependencies in a Spring Boot project include `spring-boot-starter-security`, `spring-boot-starter-test`, and `spring-security-test`; the latter two normally belong in `test` scope. The test code below uses JUnit/AssertJ and Spring Security Core without starting a Spring Boot context.

~~~java
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.DisabledException;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.authentication.dao.DaoAuthenticationProvider;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.userdetails.InMemoryUserDetailsManager;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class AccountAuthenticationComponentTest {

    private ProviderManager manager;

    @BeforeEach
    void setUp() {
        PasswordEncoder encoder = new BCryptPasswordEncoder();
        InMemoryUserDetailsManager users = new InMemoryUserDetailsManager(
                User.withUsername("lan")
                        .password(encoder.encode("correct-password"))
                        .roles("READER")
                        .build(),
                User.withUsername("disabled")
                        .password(encoder.encode("correct-password"))
                        .roles("READER")
                        .disabled(true)
                        .build());

        DaoAuthenticationProvider provider =
                new DaoAuthenticationProvider(users);
        provider.setPasswordEncoder(encoder);
        manager = new ProviderManager(List.of(provider));
    }

    private Authentication login(String username, String password) {
        return manager.authenticate(
                UsernamePasswordAuthenticationToken.unauthenticated(
                        username, password));
    }

    @Test
    void enabledUserWithCorrectPasswordCanAuthenticate() {
        Authentication result = login("lan", "correct-password");

        assertThat(result.isAuthenticated()).isTrue();
        assertThat(result.getName()).isEqualTo("lan");
        assertThat(result.getAuthorities())
                .extracting(authority -> authority.getAuthority())
                .containsExactly("ROLE_READER");
    }

    @Test
    void unknownUserIsRejectedAsBadCredentialsByDefault() {
        assertThatThrownBy(
                () -> login("unknown", "correct-password"))
                .isInstanceOf(BadCredentialsException.class);
    }

    @Test
    void disabledUserIsRejectedEvenWithCorrectPassword() {
        assertThatThrownBy(
                () -> login("disabled", "correct-password"))
                .isInstanceOf(DisabledException.class);
    }

    @Test
    void existingUserWithIncorrectPasswordIsRejected() {
        assertThatThrownBy(
                () -> login("lan", "wrong-password"))
                .isInstanceOf(BadCredentialsException.class);
    }
}
~~~

`UsernamePasswordAuthenticationToken.unauthenticated(...)` represents untrusted login input. `ProviderManager` delegates to `DaoAuthenticationProvider`, which uses `UserDetailsService` and `PasswordEncoder` to authenticate.

Key distinctions between the two layers:

- Calling `service.loadUserByUsername("unknown")` directly follows the `UserDetailsService` contract and throws `UsernameNotFoundException`.
- Calling `manager.authenticate(...)` for that username triggers `DaoAuthenticationProvider`'s default masking of missing users as `BadCredentialsException`.
- Calling `service.loadUserByUsername("disabled")` still returns user data with `isEnabled()` equal to `false`.
- Calling `manager.authenticate(...)` for that account triggers the status check, rejecting the request with `DisabledException` even when the password is right.

> **Version note:** The example uses the `DaoAuthenticationProvider(UserDetailsService)` constructor from modern Spring Security versions. If your project uses an older version, adjust provider initialization to match the available API; the core testing contracts remain the same.

## 7. Testing HTTP Behavior with spring-security-test

The component tests above verify user lookup and password authentication. However, they **do not yet** guarantee that an actual endpoint passes through the security filter chain or returns the right HTTP status.

For a Servlet application configured with HTTP Basic, `MockMvc` routes requests through the security filter chain. Assume `/api/me` requires login, `SecurityFilterChain` enables HTTP Basic, and the test context configures the same accounts as in the example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class AccountHttpSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void existingUserCanAccessProtectedEndpoint() throws Exception {
        mockMvc.perform(get("/api/me")
                        .with(httpBasic("lan", "correct-password")))
                .andExpect(status().isOk());
    }

    @Test
    void unknownUserCannotAuthenticate() throws Exception {
        mockMvc.perform(get("/api/me")
                        .with(httpBasic("unknown", "correct-password")))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void disabledUserCannotAuthenticate() throws Exception {
        mockMvc.perform(get("/api/me")
                        .with(httpBasic("disabled", "correct-password")))
                .andExpect(status().isUnauthorized());
    }
}
~~~

This is an **integration pattern** that requires endpoints, test users, and security configuration matching these assumptions. With standard HTTP Basic, both a non-existent user and a disabled account fail authentication and may both receive `401 Unauthorized`. Do not infer internal exception types solely from HTTP status codes; to assert `DisabledException` specifically, use the provider test in Section 6.

With form login or a custom `AuthenticationEntryPoint` or `AuthenticationFailureHandler`, the application may redirect or return a different error payload. Tests should reflect the actual HTTP contract. If an endpoint returns `403 Forbidden` when authenticated but lacking a role, that is an *authorization* check, not a `UserDetailsService` check.

### @WithMockUser, @WithUserDetails, and SecurityContext

| Tool | Behavior | What Does It Test? |
| --- | --- | --- |
| `@WithMockUser(username = "lan", roles = "READER")` | Creates a simulated `Authentication` in `SecurityContext` | Authorization given a principal/authorities; **does not call UserDetailsService to look up the account** |
| `@WithUserDetails("lan")` | Uses the test context's `UserDetailsService` bean to load the user and populate `SecurityContext` | Can catch a username not found by the service; **does not check password through the provider** |
| `httpBasic("lan", "correct-password")` | Sends an HTTP Basic header for filters to process | Can test both `AuthenticationManager` and the real provider **when the test context is wired properly** |

`@WithUserDetails` can load a `disabled` account and place its `Authentication` into the test `SecurityContext` without going through `DaoAuthenticationProvider`'s `isEnabled()` check. Therefore, a test using this annotation is not enough to prove that disabled accounts cannot log in. To prove login rejection rules, go through the real provider or filter.

## 8. Boundaries with Reactive, JWT, OAuth2, and OIDC

In **Spring WebFlux**, the corresponding user-loading contract is `ReactiveUserDetailsService`, returning `Mono<UserDetails>` instead of returning `UserDetails` directly. A `ReactiveUserDetailsService` implementation typically emits user data when found and `Mono.empty()` when missing; subsequent authentication steps are handled by the Reactive mechanism. Do not treat Servlet's `DaoAuthenticationProvider` as if it were a `ReactiveAuthenticationManager`.

For a Reactive application configured with HTTP Basic and an `/api/me` endpoint requiring login, an HTTP-layer test with `WebTestClient` can be written as:

~~~java
webTestClient.get()
        .uri("/api/me")
        .headers(headers ->
                headers.setBasicAuth("disabled", "correct-password"))
        .exchange()
        .expectStatus().isUnauthorized();
~~~

This snippet belongs inside a test that already has `webTestClient` bound to the application and a `disabled` user configured. When testing Reactive code, separate `ReactiveUserDetailsService` tests, `ReactiveAuthenticationManager` tests, and HTTP filter tests just as you separate layers in Servlet.

For **JWT**, token verification in a resource server typically relies on `JwtDecoder` and validators rather than a traditional `UserDetailsService` as in username/password flows (unless the application explicitly adds a user lookup step). The `jwt()` helper in `spring-security-test` simulates a user/token for authorization testing; it does not verify real JWT signatures. For **OAuth2 Login/OIDC**, `oauth2Login()` and `oidcLogin()` similarly populate a logged-in context for testing application behavior; they do not prove redirects, callbacks, or identity provider authentication work end to end.

## 9. Common Implementation and Testing Mistakes

**Confusing lookup with authentication.** A passing `loadUserByUsername("lan")` test only proves the account record was found. It does not prove the password is right, the provider accepts it, or the HTTP filter grants access.

**Throwing DisabledException inside UserDetailsService.** This mixes data-loading responsibility with authentication responsibility. With standard `DaoAuthenticationProvider`, pass the status via `UserDetails.isEnabled()` so the provider decides.

**Returning null when an account is missing.** The `UserDetailsService` contract uses `UsernameNotFoundException`. Returning `null` makes failures unpredictable and can be interpreted as a system error rather than a missing user.

**Expecting the provider to always throw UsernameNotFoundException.** `DaoAuthenticationProvider` masks this exception as `BadCredentialsException` by default. When testing, match your assertions to the layer being invoked and the actual `hideUserNotFoundExceptions` setting.

**Storing plaintext passwords in UserDetails.** `getPassword()` is meant for a password hash compatible with `PasswordEncoder`. Dummy strings in tests are only appropriate when testing service mapping; real authentication tests should use hashes produced by `PasswordEncoder`.

**Skipping authority or account-status assertions.** A service could return the right username with the wrong roles or `enabled` flag. Assert these properties right at the data layer before testing role-protected endpoints.

**Using @WithMockUser to claim disabled accounts are blocked.** This annotation neither looks up accounts nor checks account status. Replace it with real provider tests or real HTTP requests passing through the login mechanism.

**Error messages leaking account existence.** Avoid returning details to end users that distinguish "username does not exist" from "wrong password" unless explicitly required. Verify messages, error codes, and log output against your application's security policy.

**Overlooking multi-tenancy or stale cached status.** In multi-tenant applications, a username may only be unique within a tenant; the service must query the right scope. If caching `UserDetails`, ensure disablement changes take effect promptly; a newly locked account should not keep authenticating against stale cache entries.

## 10. Reinforcement Exercises

1. Add a `locked` account to the mock `AccountRepository`. Verify that `loadUserByUsername("locked")` returns `isAccountNonLocked() == false`, then use a real provider to verify `LockedException`.
2. Replace `"stored-hash"` in the provider test with `BCryptPasswordEncoder.encode("correct-password")` and verify both correct and wrong passwords. Explain why comparing two BCrypt strings produced by `encode(...)` is not a valid password check.
3. Add an endpoint restricted to the `ADMIN` role; verify that account `lan` with `ROLE_READER` authenticates yet receives `403` when calling that endpoint.
4. Write two HTTP tests for `unknown` and `disabled` using `httpBasic(...)`. Explain why both can return `401` even though the provider's internal exceptions differ.
5. Try using `@WithUserDetails("disabled")` in an authorization test. Explain clearly why that test cannot replace a login-rejection test at the provider layer.

When testing `UserDetailsService`, keep three questions distinct: **is the right record loaded, are status and authorities mapped accurately, and when that data is used to authenticate, does the system allow or reject it properly?** Answering each question at its proper layer helps your test suite catch bugs cleanly and protect real login behavior.
