# PasswordEncoder and Verifying Passwords Without Matching a Fixed Hash String

## 1. Why Can a Password Test Fail Even When the Application Is Correct?

Consider a test snippet that looks reasonable at first glance:

~~~java
PasswordEncoder encoder = new BCryptPasswordEncoder();
String encoded = encoder.encode("correct-password");

// Inappropriate way to test:
assertThat(encoded).isEqualTo("$2a$10$someFixedBCryptHashString...");
~~~

This test depends on **a single specific hash string**. With BCrypt, each time a password is encoded, the encoder normally generates a **random salt**. Consequently, two calls to `encode("correct-password")` can produce two different hashes even though both are valid and both match the same password. Comparing the full output string against a fixed value can fail simply because the salt changed.

What the application actually needs to verify is: **does the password entered by the user match the stored hash?** Spring Security provides `PasswordEncoder.matches(rawPassword, encodedPassword)` to perform this check.

This lesson belongs to the **Component Testing** chapter of the **SPRING_SECURITY_TESTING** module. The module aims to verify real authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive applications, including `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC. In this lesson, we focus on testing `PasswordEncoder` and how its behavior affects `DaoAuthenticationProvider`, then compare with HTTP testing.

After this lesson, you will be able to:

- Explain the difference between a raw password, a stored hash, a salt, and matching.
- Test `encode(...)`/`matches(...)` based on **behavior**, without relying on fixed hashes.
- Write tests for valid passwords, wrong passwords, Unicode inputs, and two encodings with different salts.
- Use `DelegatingPasswordEncoder` with the `{id}hash` format and understand the role of `upgradeEncoding(...)` when changing password policies.
- Verify that `DaoAuthenticationProvider` uses the configured encoder, then verify the HTTP flow with `MockMvc`/`WebTestClient`.

## 2. The PasswordEncoder Contract

In Spring Security, the `org.springframework.security.crypto.password.PasswordEncoder` interface provides three primary operations:

~~~java
public interface PasswordEncoder {
    String encode(CharSequence rawPassword);

    boolean matches(CharSequence rawPassword, String encodedPassword);

    default boolean upgradeEncoding(String encodedPassword) {
        return false;
    }
}
~~~

| Method | Input | Output and Purpose |
| --- | --- | --- |
| `encode(rawPassword)` | Raw password | Produces a hash for storage, potentially embedding salt and algorithm parameters |
| `matches(rawPassword, encodedPassword)` | Raw password entered by the user and **stored hash** | `true` if the password matches the hash; `false` if it does not match for formats supported by the encoder |
| `upgradeEncoding(encodedPassword)` | Existing hash | Indicates whether the hash should be re-encoded under the current encoding policy |

`PasswordEncoder` performs **one-way password hashing**; it provides no decryption method to recover the password from a hash. During login, code must pass the **raw** password as the first argument to `matches(...)` and the **previously stored** hash as the second argument.

Example of a proper check:

~~~java
PasswordEncoder encoder = new BCryptPasswordEncoder();

String rawPassword = "correct-password";
String storedHash = encoder.encode(rawPassword); // Simulates a value stored in the database.

boolean allowed = encoder.matches("correct-password", storedHash); // true
boolean denied = encoder.matches("wrong-password", storedHash);    // false
~~~

Never write `encoder.matches(encoder.encode(input), storedHash)`: the first argument must be the **raw password**, not a newly generated hash. Likewise, never use `encoder.encode(input).equals(storedHash)` to verify login. Both approaches will reject valid passwords whenever the algorithm uses a random salt.

## 3. BCrypt, Salts, and Why Hashes Are Not Fixed

BCrypt is a password-hashing algorithm with salting and a configurable computational cost (*work factor*). Salting ensures two accounts with the same password do not necessarily share the same hash; computational cost makes brute-forcing many candidate passwords expensive. BCrypt is also designed so its cost can be tuned as hardware improves.

~~~mermaid
flowchart TD
    A["Raw password: correct-password"] --> B["BCryptPasswordEncoder.encode"]
    B --> C["Generate random salt for this encode call"]
    C --> D["BCrypt with configured work factor"]
    D --> E["Hash A: stores salt and cost metadata"]
    A --> F["Another encode call"]
    F --> G["Different salt"]
    G --> H["Hash B: can differ from Hash A"]
    E --> I["matches(correct-password, Hash A) = true"]
    H --> J["matches(correct-password, Hash B) = true"]
~~~

A typical BCrypt string contains a version identifier, a cost parameter, and the encoded salt/hash data. Do not assume the full internal structure or detailed prefix is always identical across algorithms, versions, and configurations.

Two statements can both be true at the same time:

~~~text
hashA != hashB
matches("correct-password", hashA) == true
matches("correct-password", hashB) == true
~~~

Therefore, **the hash string itself is not a fixed expected value** in behavioral tests. The true expected behavior is that `matches(...)` returns `true` or `false` accurately.

> The examples in this lesson use dummy passwords strictly for testing. Real applications must manage passwords, encoder configuration, and credentials according to security policy; never write raw passwords or Authorization headers to logs.

## 4. PasswordEncoder Test Matrix

Before writing tests, separate the important cases:

| Scenario | Setup | Proper Assertion |
| --- | --- | --- |
| Valid password | `storedHash = encoder.encode(raw)` | `encoder.matches(raw, storedHash)` is `true` |
| Wrong password | Reuse the hash of the valid password | `encoder.matches(wrongRaw, storedHash)` is `false` |
| Same password encoded twice | Call `encode(raw)` twice | Each hash must verify the same `raw`; with BCrypt, the hashes typically have different salts |
| Existing hash from a previous run or database | Use a previously stored hash | A compatible encoder still verifies the raw password |
| Password with Unicode or spaces | Encode then verify the exact same string | `matches(...)` does not silently alter characters, strip accents, or `trim()` |
| Password altered by one character | Use the hash of the original string | Result is `false` |
| Hash using an older algorithm or cost | Use an encoder compatible with the old format | After successful verification, consider `upgradeEncoding(...)` |
| Corrupted hash or unsupported format | Invoke decoder/matcher with invalid data | Handled safely per implementation contract; may return `false` or report format errors |

In real authentication tests, generate hashes dynamically from known passwords and assert their properties. Fixing an input hash intentionally to test **legacy data compatibility** is a deliberate exception: that test verifies the ability to read an old storage format, not that a fresh `encode(...)` call returns that fixed string.

## 5. Testing BCryptPasswordEncoder with JUnit 5

The following is a standalone test class using JUnit Jupiter and AssertJ. The dependency providing `BCryptPasswordEncoder` is Spring Security Crypto, which is usually already included via `spring-boot-starter-security`.

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

import static org.assertj.core.api.Assertions.assertThat;

class PasswordEncoderComponentTest {

    private final PasswordEncoder encoder = new BCryptPasswordEncoder();

    @Test
    void validPasswordMatchesFreshlyEncodedHash() {
        String raw = "correct-password";
        String storedHash = encoder.encode(raw);

        assertThat(storedHash).isNotEqualTo(raw);
        assertThat(encoder.matches(raw, storedHash)).isTrue();
    }

    @Test
    void incorrectPasswordDoesNotMatchStoredHash() {
        String storedHash = encoder.encode("correct-password");

        assertThat(encoder.matches("wrong-password", storedHash)).isFalse();
        assertThat(encoder.matches("correct-password!", storedHash)).isFalse();
    }

    @Test
    void twoHashesOfSamePasswordCanDifferButBothAreValid() {
        String raw = "correct-password";
        String firstHash = encoder.encode(raw);
        String secondHash = encoder.encode(raw);

        // BCrypt generates a new salt for each encode call.
        assertThat(firstHash).isNotEqualTo(secondHash);
        assertThat(encoder.matches(raw, firstHash)).isTrue();
        assertThat(encoder.matches(raw, secondHash)).isTrue();
    }

    @ParameterizedTest
    @ValueSource(strings = {
            "mat-khau-dai-123",
            "Mật khẩu có dấu",
            " space before and after "
    })
    void supportsExactPasswordInputIncludingUnicodeAndSpaces(String raw) {
        String storedHash = encoder.encode(raw);

        assertThat(encoder.matches(raw, storedHash)).isTrue();
    }

    @Test
    void doesNotIgnorePasswordWhitespace() {
        String storedHash = encoder.encode(" exact-password ");

        assertThat(encoder.matches("exact-password", storedHash)).isFalse();
        assertThat(encoder.matches(" exact-password ", storedHash)).isTrue();
    }

    @Test
    void hashCanBeVerifiedByAnotherCompatibleEncoderInstance() {
        PasswordEncoder encoderForRegistration = new BCryptPasswordEncoder();
        PasswordEncoder encoderForLogin = new BCryptPasswordEncoder();

        String storedHash =
                encoderForRegistration.encode("correct-password");

        assertThat(encoderForLogin.matches(
                "correct-password", storedHash)).isTrue();
    }
}
~~~

The key point is that every success assertion calls `matches(raw, storedHash)`. Hashes are generated **inside the test** so the test never depends on a salt generated by an earlier run.

Asserting `firstHash != secondHash` reflects how BCrypt generates random salts. Mathematically, the probability of two calls picking the exact same salt is tiny but non-zero; if your system requires tests with zero probabilistic dependence, you can omit the inequality assertion and assert only that both hashes match.

Testing Unicode or whitespace does not mean every application should allow arbitrary password formats. It proves the encoder processes the **exact input string passed to it**. Normalization rules, maximum lengths, and password strength checks should be specified and tested independently; never automatically `trim()` passwords during authentication unless policy explicitly requires it.

## 6. Using DelegatingPasswordEncoder and the {id} Prefix

Applications may change hashing algorithms or costs over time. Spring Security provides `DelegatingPasswordEncoder` to choose the right encoder based on an algorithm identifier prefix:

~~~text
{bcrypt}<bcrypt-hash>
{pbkdf2}<pbkdf2-hash>
{argon2}<argon2-hash>
~~~

This is illustrative syntax; the payload after the prefix depends on each encoder. Never manually concatenate strings like this in production code when the encoder is already responsible for producing the storage format.

Typically, you can create the default encoder:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;

@Configuration
class PasswordConfiguration {

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }
}
~~~

In common modern Spring Security setups, the encoder returned by `PasswordEncoderFactories.createDelegatingPasswordEncoder()` encodes new passwords with BCrypt and attaches the `{bcrypt}` prefix. When calling `matches(...)`, it uses the `{id}` in the stored hash to pick the matching encoder.

Example test that does not depend on the entire hash:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;

import static org.assertj.core.api.Assertions.assertThat;

class DelegatingPasswordEncoderTest {

    @Test
    void writesAlgorithmIdAndVerifiesPassword() {
        PasswordEncoder encoder =
                PasswordEncoderFactories.createDelegatingPasswordEncoder();

        String storedHash = encoder.encode("correct-password");

        assertThat(storedHash).startsWith("{bcrypt}");
        assertThat(encoder.matches(
                "correct-password", storedHash)).isTrue();
        assertThat(encoder.matches(
                "wrong-password", storedHash)).isFalse();
    }
}
~~~

Asserting `startsWith("{bcrypt}")` verifies the factory's current **algorithm policy**. If the project deliberately switches its default encoding algorithm later, update the policy test alongside the configuration. Never require the entire hash after `{bcrypt}` to be fixed.

### When Legacy Data Lacks {id}

A plain BCrypt hash usually starts with a BCrypt marker rather than `{bcrypt}`. Passing an unprefixed hash to a default `DelegatingPasswordEncoder` can prevent the encoder from identifying the ID and cause an error. Appropriate remedies depend on the situation:

- Migrate legacy stored hashes to include the `{id}` matching their original algorithm after verifying hash provenance.
- Introduce a controlled compatibility fallback for legacy data, and remove it once migration is complete.
- Re-encode hashes under the current policy after a successful login if needed.

Never fix this by defaulting unrecognized hashes to plaintext passwords or automatically allowing login. If using a fallback mechanism, test the permitted formats explicitly.

### Upgrading Encoding Cost

`upgradeEncoding(...)` signals whether an existing hash should be upgraded according to the currently configured encoder. For example, a BCrypt hash created with a lower work factor may need re-hashing at a higher cost. Re-encoding is only possible when the application has the valid raw password, such as **right after a user logs in successfully**.

~~~java
PasswordEncoder encoder = new BCryptPasswordEncoder(12);

// storedHash: previously hashed password retrieved from storage.
if (encoder.matches(rawPassword, storedHash)
        && encoder.upgradeEncoding(storedHash)) {
    String upgradedHash = encoder.encode(rawPassword);
    // Save upgradedHash using the application's secure update mechanism.
}
~~~

This snippet illustrates the handling branch rather than a standalone program, since `rawPassword` and `storedHash` come from the application flow. Do not arbitrarily raise the work factor in every test run; high hashing cost can significantly slow down test execution. Pick a level suited to your resources and operational policy.

## 7. Testing PasswordEncoder When Used by DaoAuthenticationProvider

Testing `PasswordEncoder` directly only proves `encode/matches` works properly. In a Servlet application, `DaoAuthenticationProvider` calls `UserDetailsService` to fetch the hash and `PasswordEncoder.matches(...)` to decide authentication. You need a test going through the provider to catch bugs like **wiring the wrong encoder**, storing the wrong format, or passing the wrong password.

The following example uses real Spring Security without mocking `PasswordEncoder`:

~~~java
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.authentication.dao.DaoAuthenticationProvider;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.userdetails.InMemoryUserDetailsManager;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class PasswordAuthenticationComponentTest {

    private ProviderManager manager;

    @BeforeEach
    void setUp() {
        PasswordEncoder encoder =
                PasswordEncoderFactories.createDelegatingPasswordEncoder();

        InMemoryUserDetailsManager users = new InMemoryUserDetailsManager(
                User.withUsername("lan")
                        .password(encoder.encode("correct-password"))
                        .roles("READER")
                        .build());

        DaoAuthenticationProvider provider =
                new DaoAuthenticationProvider(users);
        provider.setPasswordEncoder(encoder);
        manager = new ProviderManager(List.of(provider));
    }

    private Authentication login(String password) {
        return manager.authenticate(
                UsernamePasswordAuthenticationToken.unauthenticated(
                        "lan", password));
    }

    @Test
    void correctPasswordAuthenticatesWithExpectedAuthority() {
        Authentication result = login("correct-password");

        assertThat(result.isAuthenticated()).isTrue();
        assertThat(result.getName()).isEqualTo("lan");
        assertThat(result.getAuthorities())
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("ROLE_READER");
    }

    @Test
    void wrongPasswordIsRejectedByRealPasswordEncoder() {
        assertThatThrownBy(() -> login("wrong-password"))
                .isInstanceOf(BadCredentialsException.class);
    }

    @Test
    void differentCapitalizationIsNotTheSamePassword() {
        assertThatThrownBy(() -> login("Correct-Password"))
                .isInstanceOf(BadCredentialsException.class);
    }
}
~~~

In `setUp()`, the hash is generated dynamically using the exact same algorithm and format as the authentication configuration. `DaoAuthenticationProvider` takes the raw password from the unauthenticated token and verifies it using the encoder. The test never needs to know the hash value, yet it verifies both real authentication and authorities.

> The example uses the `DaoAuthenticationProvider(UserDetailsService)` constructor from modern Spring Security versions. For older versions with a different construction API, adjust provider creation to match your project version.

**When should you mock PasswordEncoder?** If you are testing only the orchestration of a custom class you wrote, mocking can help confirm that the class passes the right arguments to `matches(...)`. However, mocking like `when(matches(any(), any())).thenReturn(true)` makes login tests pass even with a wrong password, proving nothing about BCrypt or authentication configuration. For this lesson's goal, prefer a real encoder.

## 8. Taking Tests to the HTTP Layer with spring-security-test

In a **Servlet** application, testing through `MockMvc` catches additional bugs such as inactive filters, the wrong `AuthenticationManager`, the wrong injected encoder, or inadvertently exposed endpoints.

Suppose a Spring Boot application has a `SecurityFilterChain` enabling HTTP Basic; `/api/profile` exists and requires authentication; and the test context has user `lan` with a password hash created by the same configured encoder from raw password `correct-password`. Then:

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
class PasswordHttpSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void correctBasicCredentialsCanAccessProfile() throws Exception {
        mockMvc.perform(get("/api/profile")
                        .with(httpBasic("lan", "correct-password")))
                .andExpect(status().isOk());
    }

    @Test
    void wrongBasicCredentialsReturnUnauthorized() throws Exception {
        mockMvc.perform(get("/api/profile")
                        .with(httpBasic("lan", "wrong-password")))
                .andExpect(status().isUnauthorized());
    }
}
~~~

This is an integration test pattern **dependent on endpoints and application configuration**; you must provide real beans and test users as assumed. Standard HTTP Basic returns `401 Unauthorized` for invalid passwords. Form login may trigger redirects; custom authentication mechanisms or `AuthenticationEntryPoint` implementations can produce other HTTP codes. `403 Forbidden` usually reflects an authorization failure once authenticated, or other security conditions like CSRF.

`@WithMockUser` and `user(...)` from `spring-security-test` allow testing endpoints with a pre-built `Authentication`. **They bypass real password verification.** A test using `@WithMockUser(username = "lan")` can pass even if the stored hash is broken or `PasswordEncoder` is misregistered.

### With Reactive Applications

In WebFlux, username/password authentication can use `UserDetailsRepositoryReactiveAuthenticationManager` together with `ReactiveUserDetailsService` and `PasswordEncoder`. Testing with `WebTestClient` confirms HTTP requests pass through the configured Reactive security chain:

~~~java
webTestClient.get()
        .uri("/api/profile")
        .headers(headers ->
                headers.setBasicAuth("lan", "wrong-password"))
        .exchange()
        .expectStatus().isUnauthorized();
~~~

This snippet is the body of a test whose `webTestClient` is bound to a Reactive application with the endpoint and HTTP Basic configured. `spring-security-test` simulation utilities for WebFlux remain useful for testing permissions, but to confirm a real `PasswordEncoder` is in use, send credentials through the application's actual authentication mechanism.

### Do JWT, OAuth2, and OIDC Use PasswordEncoder?

`PasswordEncoder` is primarily for authenticating **passwords stored as hashes**. In a resource server verifying JWTs, `JwtDecoder` and validators verify the token rather than matching a user password against a `UserDetailsService` hash. Similarly, `jwt()`, `oauth2Login()`, and `oidcLogin()` simulate user/token context for authorization testing; they do not prove that password verification or real protocol flows work.

## 9. Common Pitfalls

**Comparing a BCrypt hash string against a fixed constant.** Random salting can make `encode(...)` return a different hash on every call. Tests should rely on `matches(...)`, unless intentionally verifying compatibility with a legacy data format.

**Re-hashing the entered password and comparing with equals.** `encode(input).equals(storedHash)` can return `false` even for the right password. Use `matches(input, storedHash)` instead.

**Passing arguments to matches in the wrong order.** The method takes the raw password first and the stored hash second. Swapping them breaks authentication or triggers format errors.

**Using different encoder configurations for registration and login.** Storing hashes in one format while authenticating with another encoder or without required `{id}` prefixes causes valid users to be rejected. Test both the hash-creation branch and the authentication branch in integration tests.

**Mocking PasswordEncoder to always return true.** Such a test cannot detect wrong passwords, malformed hashes, or broken encoder configuration. Mock only when verifying a specific interaction, never to prove authentication correctness.

**Using @WithMockUser to conclude passwords are checked.** This annotation pre-populates `SecurityContext` for authorization testing and skips password verification code. Use a real provider or send HTTP requests with Basic/form login as appropriate.

**Logging raw passwords or full Basic headers.** Test data should use dummy secrets; logs must never contain real credentials. Tests can also assert that error messages do not accidentally echo passwords.

**Setting the work factor too high for all tests.** Every BCrypt `encode/matches` call consumes CPU. Use the real encoder where security verification matters, choose a sensible cost, and avoid hundreds of unnecessary hashes in test setup.

**Silently trimming whitespace or altering case.** Modifying password strings before `matches(...)` can break the login contract or cause surprising behavior. If the application has a specific input-handling policy, verify that policy explicitly.

## 10. Practice Exercises

1. Write a test that calls `BCryptPasswordEncoder.encode("same-password")` twice. Verify that each hash yields `matches("same-password", hash) == true`, then explain why assertions do not need a pre-stored sample hash.
2. Use `PasswordEncoderFactories.createDelegatingPasswordEncoder()` to create a registration hash and store it in `InMemoryUserDetailsManager`. Write two tests through `DaoAuthenticationProvider`: a correct password authenticates, and a wrong password throws `BadCredentialsException`.
3. Write a test using a password with diacritics and leading/trailing spaces. Change one character or drop one space, then verify `matches(...)` rejects it.
4. Simulate legacy BCrypt data encoded with a lower cost factor. Use `upgradeEncoding(...)` to determine whether an upgrade is needed and explain when a new hash can safely be generated.
5. Test a protected endpoint with `MockMvc` using `httpBasic(...)`. Replace it with `@WithMockUser` and explain why the second test fails to catch a misconfigured `PasswordEncoder`.

When testing passwords in Spring Security, the core criteria are **valid passwords are accepted, wrong passwords are rejected, and hash formats can be verified under the active configuration**. Anchoring tests on `matches(...)` keeps your test suite resilient to random salts while still catching real bugs in the authentication pipeline.
