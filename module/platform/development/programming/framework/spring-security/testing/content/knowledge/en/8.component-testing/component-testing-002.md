# AuthenticationManager and Choosing the Right Provider

## 1. Context: An Application Can Support Multiple Ways to Log In

Suppose a Spring Security system accepts username/password for staff, API keys for internal services, and bearer tokens for public APIs. Each credential type has its own verification logic. The component receiving the authentication request must **route that credential to the right mechanism**, and then return a uniform result to the rest of the application.

In Servlet-based Spring Security, the central contract is `AuthenticationManager`. The common implementation `ProviderManager` coordinates a list of `AuthenticationProvider` instances in registration order. Understanding provider selection is essential when testing valid logins, invalid credentials, disabled accounts, and configurations with multiple security mechanisms.

This lesson belongs to the **Component Testing** chapter of the **SPRING_SECURITY_TESTING** module. Beyond Java-level orchestration tests, it connects to `spring-security-test`, `MockMvc`, and `WebTestClient` to verify HTTP flows, `SecurityContext`, and authorization in Servlet or Reactive applications. Simulated helpers such as `@WithMockUser` and JWT/OAuth2/OIDC post-processors are also contrasted with testing real authentication.

After this lesson, you will be able to:

- Distinguish the roles of `AuthenticationManager`, `ProviderManager`, and `AuthenticationProvider`.
- Explain how `supports(...)`, provider ordering, returning `null`, and exception types determine execution flow.
- Write tests proving that an unsupported provider is skipped, while a subsequent provider can be tried when an earlier one abstains or fails.
- Verify exception behavior, parent managers, and authenticated results.
- Recognize the limits of mock-based tests and add HTTP or real-provider tests when needed.

## 2. Role of AuthenticationManager

`AuthenticationManager` defines a single method:

~~~java
public interface AuthenticationManager {
    Authentication authenticate(Authentication authentication)
            throws AuthenticationException;
}
~~~

The input `Authentication` holds the principal and credentials provided by the caller; in password login, this is typically an **unauthenticated** `UsernamePasswordAuthenticationToken`. A successful outcome returns an authenticated `Authentication` with the appropriate principal and authorities. If authentication fails, the method throws an `AuthenticationException`.

`AuthenticationManager` is a **contract**, not a mandate that every application use one specific authentication style. `ProviderManager` is the implementation that coordinates an ordered list of providers. Each `AuthenticationProvider` exposes two key operations:

~~~java
Authentication authenticate(Authentication authentication)
        throws AuthenticationException;

boolean supports(Class<?> authentication);
~~~

| Component | Responsibility | What to Verify |
| --- | --- | --- |
| `AuthenticationManager` | Accepts an authentication request and returns a result or throws | Overall authentication flow produces the right outcome |
| `ProviderManager` | Iterates over the provider list, handles outcomes and optional parent | Right provider is invoked, in the right order, stopping or continuing under the right conditions |
| `AuthenticationProvider` | Accepts one or more token types and verifies proof | `supports(...)` and `authenticate(...)` logic behave correctly |
| `Authentication` | Represents both input credentials and authenticated result | Principal, credentials, authorities, `isAuthenticated()` |
| `SecurityContext` | Stores the `Authentication` for the current security context | Populated by filters or a component that explicitly manages the context |

**Boundary note:** Calling `authenticationManager.authenticate(...)` directly does not automatically place the result into `SecurityContextHolder` and does not generate HTTP status codes. During a web request, security filters coordinate those steps according to configuration.

## 3. How Does ProviderManager Select a Provider?

`ProviderManager` inspects each provider in **list order**. For the input token, it calls `supports(authentication.getClass())`. Only providers returning `true` have `authenticate(authentication)` called.

A provider's outcome can be a successful result, `null` to defer to the next provider, or an exception. Core flow:

~~~mermaid
flowchart TD
    A["ProviderManager.authenticate(token)"] --> B{"More providers in list?"}
    B -- "Yes" --> C{"supports(token.getClass())?"}
    C -- "No" --> B
    C -- "Yes" --> D["provider.authenticate(token)"]
    D -- "Returns Authentication" --> E["Done: erase credentials if configured, return result"]
    D -- "Returns null" --> B
    D -- "Ordinary AuthenticationException" --> F["Record error; try next provider"]
    F --> B
    D -- "AccountStatusException or InternalAuthenticationServiceException" --> G["Stop and throw exception"]
    B -- "No" --> H{"Has parent AuthenticationManager?"}
    H -- "Yes" --> I["Try parent"]
    I -- "Success" --> E
    I -- "Failure" --> J["Throw appropriate exception"]
    H -- "No" --> J
~~~

The diagram shows the main branches of `ProviderManager`; which exception is ultimately remembered or thrown depends on the specific providers and parent outcomes.

### 3.1. supports(...) Selects by Token Type

Common examples:

- `DaoAuthenticationProvider` supports `UsernamePasswordAuthenticationToken` to verify username/password via `UserDetailsService` and `PasswordEncoder`.
- A custom provider might support only an application-defined `ApiKeyAuthenticationToken`.
- Providers handling bearer tokens or OAuth2 mechanisms have their own token types or contracts depending on configuration.

If a provider reports `supports(...) == false`, `ProviderManager` **skips** calling `authenticate(...)` on that provider. Supporting a token type does not guarantee authentication will succeed: the provider still checks credentials, account status, and any required business rules.

Never use `supports(...)` to check usernames, passwords, or roles; it is designed solely to determine whether a provider can handle an **Authentication type**. If two providers both support the same token class, both may be tried in sequence.

### 3.2. Meaning of null, Success, and Exceptions

| Outcome of Current Provider | Typical ProviderManager Behavior |
| --- | --- |
| `supports(...) == false` | Does not call `authenticate(...)`; tries next provider |
| `authenticate(...)` returns `null` | Provider abstains; tries next provider |
| `authenticate(...)` returns a successful `Authentication` | Stops iteration; returns result, usually erasing sensitive credentials |
| Throws `BadCredentialsException` or ordinary `AuthenticationException` | Records error; may try next provider |
| Throws `AccountStatusException`, e.g., `DisabledException` or `LockedException` | Stops immediately; does not try later providers |
| Throws `InternalAuthenticationServiceException` | Stops immediately; does not continue to later providers |
| No provider handles it and no parent exists | Throws `ProviderNotFoundException` |
| No provider succeeds but a parent exists | May delegate to parent; parent's result/exception affects final outcome |

**Security implication to remember:** A `BadCredentialsException` from one provider **does not automatically prevent** a later provider from authenticating successfully if that later provider also supports the input token. Therefore, providers sharing the same token type must be configured and tested carefully; never assume "wrong password on the first provider" terminates the entire chain.

### 3.3. Provider Order and Parent Manager

An example registering two providers:

~~~java
AuthenticationManager manager = new ProviderManager(
        List.of(apiKeyProvider, daoAuthenticationProvider));
~~~

The snippet assumes both provider variables are already initialized. If `apiKeyProvider` supports only API key tokens, it is skipped for `UsernamePasswordAuthenticationToken` and `daoAuthenticationProvider` handles it. If both support the same token type, **ordering and return/exception behavior** become part of the outcome.

`ProviderManager` can also accept a parent `AuthenticationManager`. The parent provides an additional fallback layer when the local provider list does not authenticate the request. When testing multiple security chains or multi-layered authentication configs, account for the parent as well; checking only the local provider list can miss the final authentication path.

## 4. Testing Provider Selection with JUnit 5 and Mockito

The first goal is to isolate **ProviderManager's routing rules**. Mockito lets you observe exactly which provider is called without depending on a database, BCrypt, or HTTP endpoints. The example below uses Spring Security Core, JUnit Jupiter, AssertJ, and Mockito (provided in many projects via `spring-boot-starter-test`).

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.DisabledException;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.authentication.ProviderNotFoundException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ProviderManagerRoutingTest {

    private static Authentication request() {
        return UsernamePasswordAuthenticationToken.unauthenticated(
                "lan", "test-password");
    }

    private static Authentication success(String username) {
        return UsernamePasswordAuthenticationToken.authenticated(
                username,
                "temporary-credential",
                AuthorityUtils.createAuthorityList("ROLE_READER"));
    }

    @Test
    void skipsProviderThatDoesNotSupportTokenType() {
        AuthenticationProvider apiKey = mock(AuthenticationProvider.class);
        AuthenticationProvider password = mock(AuthenticationProvider.class);

        when(apiKey.supports(UsernamePasswordAuthenticationToken.class))
                .thenReturn(false);
        when(password.supports(UsernamePasswordAuthenticationToken.class))
                .thenReturn(true);
        when(password.authenticate(any(Authentication.class)))
                .thenReturn(success("lan"));

        AuthenticationManager manager =
                new ProviderManager(List.of(apiKey, password));

        Authentication result = manager.authenticate(request());

        assertThat(result.isAuthenticated()).isTrue();
        assertThat(result.getName()).isEqualTo("lan");
        assertThat(result.getCredentials()).isNull();
        verify(apiKey, never()).authenticate(any(Authentication.class));
        verify(password).authenticate(any(Authentication.class));
    }

    @Test
    void triesNextSupportingProviderWhenPreviousReturnsNull() {
        AuthenticationProvider first = mock(AuthenticationProvider.class);
        AuthenticationProvider second = mock(AuthenticationProvider.class);

        when(first.supports(UsernamePasswordAuthenticationToken.class))
                .thenReturn(true);
        when(second.supports(UsernamePasswordAuthenticationToken.class))
                .thenReturn(true);
        when(first.authenticate(any(Authentication.class))).thenReturn(null);
        when(second.authenticate(any(Authentication.class)))
                .thenReturn(success("lan"));

        Authentication result =
                new ProviderManager(List.of(first, second)).authenticate(request());

        assertThat(result.isAuthenticated()).isTrue();
        verify(first).authenticate(any(Authentication.class));
        verify(second).authenticate(any(Authentication.class));
    }

    @Test
    void ordinaryBadCredentialsExceptionDoesNotAlwaysStopChain() {
        AuthenticationProvider first = mock(AuthenticationProvider.class);
        AuthenticationProvider second = mock(AuthenticationProvider.class);

        when(first.supports(UsernamePasswordAuthenticationToken.class))
                .thenReturn(true);
        when(second.supports(UsernamePasswordAuthenticationToken.class))
                .thenReturn(true);
        when(first.authenticate(any(Authentication.class)))
                .thenThrow(new BadCredentialsException("rejected by first"));
        when(second.authenticate(any(Authentication.class)))
                .thenReturn(success("lan"));

        Authentication result =
                new ProviderManager(List.of(first, second)).authenticate(request());

        assertThat(result.isAuthenticated()).isTrue();
        verify(second).authenticate(any(Authentication.class));
    }

    @Test
    void disabledAccountStopsProviderChainImmediately() {
        AuthenticationProvider first = mock(AuthenticationProvider.class);
        AuthenticationProvider second = mock(AuthenticationProvider.class);

        when(first.supports(UsernamePasswordAuthenticationToken.class))
                .thenReturn(true);
        when(second.supports(UsernamePasswordAuthenticationToken.class))
                .thenReturn(true);
        when(first.authenticate(any(Authentication.class)))
                .thenThrow(new DisabledException("account is disabled"));

        ProviderManager manager = new ProviderManager(List.of(first, second));

        assertThatThrownBy(() -> manager.authenticate(request()))
                .isInstanceOf(DisabledException.class);
        verify(second, never()).authenticate(any(Authentication.class));
    }

    @Test
    void failsWhenNoProviderCanHandleTokenAndThereIsNoParent() {
        AuthenticationProvider apiKey = mock(AuthenticationProvider.class);
        when(apiKey.supports(UsernamePasswordAuthenticationToken.class))
                .thenReturn(false);

        ProviderManager manager = new ProviderManager(List.of(apiKey));

        assertThatThrownBy(() -> manager.authenticate(request()))
                .isInstanceOf(ProviderNotFoundException.class);
        verify(apiKey, never()).authenticate(any(Authentication.class));
    }

    @Test
    void delegatesToParentWhenLocalProvidersCannotAuthenticate() {
        AuthenticationProvider apiKey = mock(AuthenticationProvider.class);
        when(apiKey.supports(UsernamePasswordAuthenticationToken.class))
                .thenReturn(false);

        AuthenticationManager parent = authentication -> success("from-parent");
        ProviderManager manager =
                new ProviderManager(List.of(apiKey), parent);

        Authentication result = manager.authenticate(request());

        assertThat(result.getName()).isEqualTo("from-parent");
        assertThat(result.isAuthenticated()).isTrue();
        verify(apiKey, never()).authenticate(any(Authentication.class));
    }
}
~~~

### Reading the Results Properly

These tests demonstrate `ProviderManager`'s **provider selection and fallback** mechanism:

1. A provider that does not support the token type is skipped; when a later provider succeeds, the manager returns the authenticated principal.
2. Returning `null` lets the chain continue; ordinary authentication exceptions such as `BadCredentialsException` can also allow the next provider to try.
3. An account-status exception like `DisabledException` halts the chain, preventing another provider from bypassing the disabled state.
4. If no provider supports the token, the manager throws `ProviderNotFoundException` unless a parent handles it.
5. By default, `ProviderManager` asks results implementing `CredentialsContainer` to erase credentials after success. In the first test, `UsernamePasswordAuthenticationToken` has its credentials cleared, so `getCredentials()` is `null`.

Because the providers here are **mocked**, these tests do not verify real passwords or identity service connectivity. Do not use their results to claim `DaoAuthenticationProvider` can load users or check BCrypt passwords correctly.

## 5. Adding a Real-Provider Integration Test

To verify a username/password authentication branch, use a real `DaoAuthenticationProvider`, `InMemoryUserDetailsManager`, and `BCryptPasswordEncoder`. The next example is independent of the test class in Section 4:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.BadCredentialsException;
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

class ProviderManagerWithDaoTest {

    @Test
    void managerAcceptsCorrectPasswordAndRejectsWrongPassword() {
        PasswordEncoder encoder = new BCryptPasswordEncoder();
        InMemoryUserDetailsManager users = new InMemoryUserDetailsManager(
                User.withUsername("lan")
                        .password(encoder.encode("correct-password"))
                        .roles("READER")
                        .build());

        DaoAuthenticationProvider dao = new DaoAuthenticationProvider(users);
        dao.setPasswordEncoder(encoder);

        ProviderManager manager = new ProviderManager(List.of(dao));

        Authentication valid = manager.authenticate(
                UsernamePasswordAuthenticationToken.unauthenticated(
                        "lan", "correct-password"));

        assertThat(valid.isAuthenticated()).isTrue();
        assertThat(valid.getName()).isEqualTo("lan");
        assertThat(valid.getAuthorities())
                .extracting(authority -> authority.getAuthority())
                .contains("ROLE_READER");

        assertThatThrownBy(() -> manager.authenticate(
                UsernamePasswordAuthenticationToken.unauthenticated(
                        "lan", "wrong-password")))
                .isInstanceOf(BadCredentialsException.class);
    }
}
~~~

The example uses the `DaoAuthenticationProvider(UserDetailsService)` constructor for modern Spring Security versions. If your project uses an older version with a different initialization API, adjust the provider setup accordingly.

Unlike Mockito tests, this test calls `UserDetailsService`, verifies the password hash with `PasswordEncoder.matches(...)`, and produces an authenticated `Authentication` via the real provider. It still **does not verify** that filters, endpoints, or HTTP permissions are configured properly.

## 6. Connecting to HTTP Testing with spring-security-test

In a Servlet application, a login filter (such as `BasicAuthenticationFilter`) constructs an unauthenticated `Authentication` and invokes the configured `AuthenticationManager`. On success, the result is stored in `SecurityContext` for further request processing and authorization checks. On failure, the filter and entry point determine the HTTP response.

With a Spring Boot application that has a `SecurityFilterChain` using HTTP Basic, account `lan` / `correct-password`, `/api/profile` requiring login, and `/api/admin` requiring `ADMIN`, you can write tests like this:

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
class AuthenticationManagerHttpTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void validCredentialsCanAccessProtectedEndpoint() throws Exception {
        mockMvc.perform(get("/api/profile")
                        .with(httpBasic("lan", "correct-password")))
                .andExpect(status().isOk());
    }

    @Test
    void invalidCredentialsAreRejected() throws Exception {
        mockMvc.perform(get("/api/profile")
                        .with(httpBasic("lan", "wrong-password")))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedReaderCannotAccessAdminEndpoint() throws Exception {
        mockMvc.perform(get("/api/admin")
                        .with(httpBasic("lan", "correct-password")))
                .andExpect(status().isForbidden());
    }
}
~~~

This is an **application-configuration-dependent test pattern**: you must provide real endpoints and ensure `UserDetailsService`/`AuthenticationManager` in the test context points to the intended provider. Status `401` for invalid credentials and `403` for insufficient roles reflect standard HTTP Basic configuration; if using form login, API keys, or custom entry points, adjust assertions to match your designed responses.

`httpBasic(...)` sends a Basic header to the filter to verify login credentials. By contrast, `@WithMockUser` and the `user(...)` request post-processor pre-populate an `Authentication` in `SecurityContext`. They are useful for testing authorization, but they **do not prove** that `AuthenticationManager` picked a provider or verified real credentials.

| What You Want to Confirm | Appropriate Testing Layer |
| --- | --- |
| Which provider is evaluated, which is skipped, and when the chain stops | JUnit + Mockito on `ProviderManager` |
| Valid/invalid passwords are actually checked | `ProviderManager` + `DaoAuthenticationProvider` + real encoder |
| HTTP request passes through filters, authentication, authorization, and returns a response | `MockMvc` with real Spring Security configuration |
| Controller only allows callers with matching roles | `MockMvc` with `@WithMockUser` or `user(...)` |
| JWT signature, issuer, and audience are verified | Test real `JwtDecoder`/validator and resource server |
| Endpoint denies/allows a user with a simulated JWT | `jwt()` in `spring-security-test`; real JWT decoding is skipped |

## 7. Corresponding Mechanisms in Reactive and OAuth2/OIDC

**Spring WebFlux** uses the `ReactiveAuthenticationManager` interface with a `Mono<Authentication>` reactive contract instead of the synchronous `AuthenticationManager`. When multiple authentication methods exist, a reactive dispatcher such as `DelegatingReactiveAuthenticationManager` can be used; Reactor result semantics and behavior when a manager fails to authenticate must be tested against the Reactive contract rather than extrapolating all `ProviderManager` rules directly to WebFlux.

With `WebTestClient` bound to a Reactive application that enables HTTP Basic, you can verify invalid credentials at the HTTP layer:

~~~java
webTestClient.get()
        .uri("/api/profile")
        .headers(headers -> headers.setBasicAuth("lan", "wrong-password"))
        .exchange()
        .expectStatus().isUnauthorized();
~~~

The snippet above belongs inside a test with a configured `webTestClient`; the endpoint and HTTP Basic setup must exist in the application. To simulate users in WebFlux, `spring-security-test` also provides helpers compatible with `WebTestClient`, though simulated results likewise do not verify real password authentication.

For **JWT bearer tokens**, filters pass tokens to resource server authentication components differently from username/password flows. Tests using only `jwt()` from `spring-security-test` mock the principal and authorities, so they cannot prove signatures or claims are checked properly by validators. For **OAuth2 Login/OIDC**, `oauth2Login()` and `oidcLogin()` set post-login user context; verifying redirects, callbacks, code exchange, and real tokens requires a separate testing layer.

## 8. Common Errors and How to Spot Them

**Confusing supports with authenticate.** `supports(...)` only indicates whether a provider can handle a **token type**. Do not check credentials or authorization inside it. Tests should confirm that an unsupported provider **is not called**.

**Assuming any AuthenticationException stops the chain.** `ProviderManager` can continue after `BadCredentialsException` and stop immediately after `AccountStatusException` or `InternalAuthenticationServiceException`. Write both "continue" and "stop" tests.

**Two providers supporting the same token type with conflicting credential rules.** Registering providers in the wrong order or having an overly permissive provider can prevent requests from being validated as intended. Test ordering, handling capability, and every branch that can return success.

**Ignoring the parent manager.** A test inspecting only the child provider list might falsely conclude "no provider can handle this," while the parent still authenticates successfully. Make parent presence or absence explicit in tests.

**Using an authenticated token as login test input.** `UsernamePasswordAuthenticationToken.authenticated(...)` is appropriate when mocking a provider's output in routing tests, but real password tests must use `unauthenticated(...)` so the provider validates untrusted input.

**Assuming calling AuthenticationManager logs the user into a session.** Populating `SecurityContext`, saving the context, or creating a session is handled by other components in the application flow. Direct manager tests do not prove those behaviors.

**Writing HTTP assertions that mismatch configuration.** Wrong credentials with HTTP Basic typically return `401`; authenticated callers missing a role typically receive `403`. Form login may redirect; HTTP POST failing with `403` can also be caused by CSRF. Identify the exact failing layer before blaming the provider.

## 9. Practice Exercises

1. Extend `ProviderManagerRoutingTest` with a case where the first provider throws `BadCredentialsException` and the second returns `null`. Explain why authentication does not succeed and which exception is thrown when the chain finishes.
2. Add a case where the first provider throws `LockedException`; verify that the second provider is not invoked even though it supports the input token.
3. Create a custom provider for a dedicated `Authentication` type (e.g., API key) and combine it with `DaoAuthenticationProvider`. Test both token types, then reverse their order to observe when ordering actually matters.
4. Test a real endpoint with `MockMvc` and `httpBasic(...)`, then replace it with `@WithMockUser`. Explain what evidence about `AuthenticationManager` the second test fails to provide.

A solid test suite verifies **token routing**, **provider success/failure conditions**, and **impact on HTTP responses** at the right layers. That way, changing Spring Security configuration or adding a new authentication mechanism is far less likely to silently open an unintended login path.
