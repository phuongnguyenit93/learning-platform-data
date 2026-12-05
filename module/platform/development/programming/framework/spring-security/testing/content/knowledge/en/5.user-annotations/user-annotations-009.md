# Requiring the User to Exist Before the Annotation Is Processed

## 1. Why Must the User Exist at the Right Time?

When using `@WithUserDetails`, Spring Security Test needs to call `UserDetailsService.loadUserByUsername(username)` to obtain the principal. Therefore, the requested account must be queryable **before the annotation sets up the `SecurityContext`**. If the data is created only after that point, the test can fail right during the preparation phase, before the `@Test` method body runs.

A common scenario is a test class creating accounts in `@BeforeEach`, while `@WithUserDetails` is processed before `@BeforeEach` by default. In that case, the service looks up the user too early and throws `UsernameNotFoundException`. The fix is to understand the test lifecycle and pick the right timing via `setupBefore`, or prepare the data earlier.

This lesson belongs to the **User Annotations** chapter of the **SPRING_SECURITY_TESTING** module. The module helps you verify authentication, authorization, and real HTTP protection with `spring-security-test` on Servlet and Reactive applications using `MockMvc`, `WebTestClient`, `SecurityContext`, and mocked JWT/OAuth2/OIDC identities.

After this lesson, you will be able to:

- Explain why account data must be ready before `@WithUserDetails` is processed.
- Distinguish between the two lifecycle timings: `TEST_METHOD` and `TEST_EXECUTION`.
- Choose among pre-test data seeding, `@Sql`, `@BeforeEach`, or pre-initialized data.
- Understand transactions, rollbacks, and data visibility for `UserDetailsService`.
- Distinguish `SecurityContext` preparation failures from an endpoint's HTTP `401`.
- Diagnose errors when a test slice is missing a service or fixtures have not yet been created.

## 2. Core Precondition of `@WithUserDetails`

The annotation:

```java
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "accountDetailsService"
)
```

is processed by `WithUserDetailsSecurityContextFactory`. The factory retrieves the `UserDetailsService` bean from the `ApplicationContext` and calls:

```java
UserDetails user = userDetailsService.loadUserByUsername("mai");
```

After receiving `UserDetails`, the factory builds an authenticated `Authentication` and places it into the `SecurityContext` for the test. This means:

1. The `accountDetailsService` bean must exist in the context.
2. The bean must be an appropriate `UserDetailsService` implementation.
3. The username `mai` must be found by the service at the moment of invocation.
4. Any repository, database, or data source the service depends on must be ready.
5. The service must return a valid `UserDetails`, not `null`.

```mermaid
flowchart TD
    A["Spring Test prepares test"] --> B["Process @WithUserDetails"]
    B --> C["Resolve UserDetailsService"]
    C --> D["loadUserByUsername(username)"]
    D --> E{"Account found?"}
    E -->|Yes| F["Create Authentication"]
    F --> G["Set SecurityContext"]
    G --> H["Run @Test method body"]
    E -->|No| I["Setup fails: UsernameNotFoundException"]
    I --> J["@Test body has not run"]
```

Unlike `@WithMockUser`, this annotation does not synthesize a user from the passed username and roles. `@WithMockUser` needs no account in the database; `@WithUserDetails` depends on real data that the service can load.

## 3. Lifecycle Order: `TEST_METHOD` vs. `TEST_EXECUTION`

The `setupBefore` attribute of `@WithUserDetails` determines which Spring Test event triggers context setup. The default value is `TestExecutionEvent.TEST_METHOD`.

In JUnit 5 integrated with Spring Test, the key execution sequence simplifies to:

```text
Spring Test beforeTestMethod
    |
    +-- setupBefore = TEST_METHOD (default)
    |       |
    |       +-- @WithUserDetails calls loadUserByUsername(...)
    |
JUnit 5 @BeforeEach
    |
Spring Test beforeTestExecution
    |
    +-- setupBefore = TEST_EXECUTION
    |       |
    |       +-- @WithUserDetails calls loadUserByUsername(...)
    |
@Test method body
    |
@AfterEach
    |
Spring Test afterTestMethod / clear SecurityContext
```

| Value | Timing | Is Data Created in `@BeforeEach` Present Yet? |
| --- | --- | --- |
| `TEST_METHOD` (default) | Before `@BeforeEach` | No |
| `TEST_EXECUTION` | After `@BeforeEach`, before the `@Test` body | Yes, if `@BeforeEach` saved it successfully |

This is the deciding factor when fixtures are created per test:

```java
@Test
@WithUserDetails("mai")
void loadsMai() {
    // If mai is only created inside @BeforeEach,
    // the default factory may run before mai exists.
}
```

If you want to keep fixture creation in `@BeforeEach`, change the timing:

```java
@Test
@WithUserDetails(
    value = "mai",
    setupBefore = TestExecutionEvent.TEST_EXECUTION
)
void loadsMaiAfterFixture() {
    // @BeforeEach has already run and created mai before the test body starts.
}
```

Imports:

```java
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithUserDetails;
```

Changing `setupBefore` only changes **when the service is called**. It does not alter how the service looks up users, bypass the requirement for the bean to exist, or create data automatically.

## 4. Failure Example When Creating Users in `@BeforeEach`

Suppose a repository stores accounts and `AccountDetailsService` uses the repository to load users:

```java
@Service("accountDetailsService")
class AccountDetailsService implements UserDetailsService {

    private final AccountRepository repository;

    AccountDetailsService(AccountRepository repository) {
        this.repository = repository;
    }

    @Override
    public UserDetails loadUserByUsername(String username) {
        Account account = repository.findByUsername(username)
                .orElseThrow(() ->
                        new UsernameNotFoundException("Account not found"));

        return User.withUsername(account.getUsername())
                .password(account.getPasswordHash())
                .authorities(account.getAuthorities().toArray(String[]::new))
                .build();
    }
}
```

The test below has an ordering issue:

```java
@SpringBootTest
@Transactional
class AccountSecurityTest {

    @Autowired
    AccountRepository accountRepository;

    @BeforeEach
    void setUp() {
        accountRepository.save(new Account(
                "mai",
                "{noop}test-password",
                Set.of("account:read")
        ));
    }

    @Test
    @WithUserDetails(
        value = "mai",
        userDetailsServiceBeanName = "accountDetailsService"
    )
    void userCanBeLoaded() {
        // Execution may never reach here:
        // @WithUserDetails runs before @BeforeEach by default.
    }
}
```

Because `@WithUserDetails` sets up the context at `TEST_METHOD` by default, the factory looks up `mai` before JUnit calls `setUp()`. If the account is not already present, the test fails during setup.

Fix it by choosing `TEST_EXECUTION`:

```java
@Test
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "accountDetailsService",
    setupBefore = TestExecutionEvent.TEST_EXECUTION
)
void userCanBeLoadedAfterFixture() {
    Authentication authentication = SecurityContextHolder.getContext()
            .getAuthentication();

    assertThat(authentication.getName()).isEqualTo("mai");
    assertThat(authentication.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .contains("account:read");
}
```

In this example, `@BeforeEach` creates and saves `mai`; then the listener sets up the context in `beforeTestExecution`, at which point the service queries the account. When the test uses a Spring-managed transaction, writes and reads within the same transaction normally see the newly saved data. If the repository or service runs across a different transaction/connection, inspect isolation and commit/visibility behavior.

## 5. Preparing Users Earlier with `@Sql`

If the fixture is static data, you can seed it with a SQL script before each test:

```sql
-- src/test/resources/sql/insert-account-mai.sql
INSERT INTO accounts (username, password_hash, enabled)
VALUES ('mai', '{noop}test-password', TRUE);

INSERT INTO account_authorities (account_id, authority)
SELECT id, 'account:read'
FROM accounts
WHERE username = 'mai';
```

Usage:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Sql("/sql/insert-account-mai.sql")
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "accountDetailsService"
)
class AccountSqlSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void seededUserCanReadAccount() throws Exception {
        mockMvc.perform(get("/account"))
                .andExpect(status().isOk());
    }
}
```

By default, `@Sql` runs scripts in the `BEFORE_TEST_METHOD` phase. In a standard Spring Test setup, the script runs before the test body executes; SQL listeners are ordered so fixtures can be ready for the listener setting up the security context. If the project customizes `TestExecutionListener` or transactions, verify the actual execution order. You can also specify the phase explicitly:

```java
@Sql(
    scripts = "/sql/insert-account-mai.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
```

If cleanup is needed after the test, use a cleanup script in `AFTER_TEST_METHOD` or an appropriate transaction rollback:

```java
@Sql(
    scripts = "/sql/delete-account-mai.sql",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD
)
```

Do not leave test data lingering unexpectedly across tests. If usernames have a unique constraint, repeated seeding can cause duplicate-key errors. Use a pre-insert cleanup script, an isolated test database, or transaction rollbacks to guarantee isolation.

## 6. Fixtures from `@BeforeAll` or Pre-Initialized Data

Another option is preparing accounts before any test method starts, such as:

- Seed data in migrations or test database initialization scripts.
- Fixtures created during context startup.
- `@BeforeAll` when using JUnit 5 and suitable configuration.

Example with `@BeforeAll` and `PER_CLASS` lifecycle:

```java
@SpringBootTest
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedAccountSecurityTest {

    @Autowired
    AccountRepository accountRepository;

    @BeforeAll
    void seedSharedAccount() {
        if (!accountRepository.existsByUsername("mai")) {
            accountRepository.save(new Account(
                    "mai",
                    "{noop}test-password",
                    Set.of("account:read")
            ));
        }
    }

    @Test
    @WithUserDetails("mai")
    void firstTestCanLoadAccount() {
        // mai already exists before the test methods.
    }
}
```

Because the data already exists before each `beforeTestMethod`, the default `TEST_METHOD` can be used. However, shared fixtures make tests depend on shared state and require explicit cleanup. Consider transactions, execution order, parallel tests, and multiple classes seeding the same username. For per-test data, `@BeforeEach` combined with `TEST_EXECUTION` is generally easier to isolate.

## 7. Transactions, Flushing, Rollback, and Visibility

A user may have been created in a test yet still remain invisible to the service if the two operations do not see the same data. Distinguish these cases:

| Scenario | Behavior to Check |
| --- | --- |
| Repository saves and service reads in the same test transaction | Typically sees data within that transaction |
| Using JPA and queries need SQL pushed to the DB | `saveAndFlush` can flush SQL before reading |
| Service reads via another transaction or another thread | Uncommitted data may not be visible depending on isolation/connection |
| Test transaction rolls back after the method | Fixture is undone, preventing leaks into the next test |
| Data seeded outside the test transaction | Requires explicit cleanup or database reset |

`flush()` is not `commit()`. If the service queries inside the same transaction, flushing can suffice for the query to see the record; if the service uses a separate transaction, uncommitted records may still be invisible. Do not treat `saveAndFlush` as a cure-all for visibility issues.

Example:

```java
@BeforeEach
void setUp() {
    accountRepository.saveAndFlush(
            new Account("mai", "{noop}test-password",
                    Set.of("account:read"))
    );
}
```

Combined with `setupBefore = TEST_EXECUTION`, the service loads the account after the fixture. If it still cannot be found, check the datasource the service uses, transaction propagation, schema, tenant filters, and the saved username value.

### Caution with Parallel Tests

If multiple tests concurrently insert the username `mai` into a shared database, you may hit duplicate-key errors or tests reading each other's data. Use test-specific usernames, rollbacks, isolated schemas/databases, or idempotent fixture seeding. Never rely on test execution order for data from an earlier test to exist for a later test.

## 8. Account Existence vs. Successful Authentication

`@WithUserDetails` proves the service can load `UserDetails` and Spring Test builds a context from that object. It does not run the login flow through `AuthenticationManager` or `AuthenticationProvider`.

Therefore, distinguish:

| Condition | Meaning | Checked Automatically by `@WithUserDetails`? |
| --- | --- | --- |
| Username exists in the data source | Service finds the account | Yes |
| Service returns principal and authorities | Usable as a test authentication | Yes |
| Entered password matches password hash | Credential verification | No |
| `PasswordEncoder.matches` is called | Password checking | No |
| Disabled/locked account rejected by `AuthenticationProvider` | Account authentication policy | Not fully |
| JWT has valid signature, issuer, and expiry | Token authentication | No |

A `UserDetails` may report `isEnabled() == false`, yet `@WithUserDetails`'s factory is not a full login workflow checking account status. If you want to prove a disabled account cannot log in, test through the real authentication provider or login endpoint.

## 9. Distinguishing Setup Errors from HTTP `401`/`403`

One common mistake is using `@WithUserDetails` with a nonexistent username and expecting the endpoint to return `401`. In reality, if the factory cannot load the user, the failure occurs **before the HTTP request is executed**:

```java
@Test
@WithUserDetails("nonexistent")
void missingAccount() {
    // The test body does not run if loadUserByUsername throws an exception.
}
```

| Error | Timing | Meaning |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` | During test context creation | Service bean not found |
| `NoUniqueBeanDefinitionException` | During service resolution | Multiple matching beans, unable to pick one |
| `UsernameNotFoundException` | When factory calls service | Username does not exist in the selected source |
| `401 Unauthorized` | When request passes through filter chain | Unauthenticated per the application's mechanism |
| `403 Forbidden` | When authorization denies access | Current identity lacks permission or request is blocked by another guard such as CSRF |

To test HTTP `401` for guests, use `@WithAnonymousUser` or send a request without credentials through the filter chain, depending on your goal. To test login with a nonexistent username, submit credentials to the authentication endpoint and check the entry point/response. Never use a `@WithUserDetails` fixture error as a substitute for an HTTP test.

## 10. Using in `@WebMvcTest` and Test Slices

`@WebMvcTest` loads only a slice of the `ApplicationContext` for MVC testing. `UserDetailsService` beans and repositories may not be auto-loaded. Even if the username exists in the database, the annotation still fails if the service is absent from the context slice.

Ways to handle this:

| Approach | When Suitable |
| --- | --- |
| `@SpringBootTest` | Need real services, repositories, datasource, and security config |
| `@Import(AccountDetailsService.class)` | Want to include the service implementation in the MVC slice |
| `@MockitoBean` or `@MockBean` for repository | Want to test the real service while isolating persistence |
| `@TestConfiguration` providing `UserDetailsService` | Want a controlled user source for a slice test |
| `@WithMockUser` | Only need a mock principal and authorities without a real service |

Example with a real service and mocked repository:

```java
@WebMvcTest(AccountController.class)
@Import({AccountSecurityConfig.class, AccountDetailsService.class})
class AccountControllerSliceTest {

    @MockitoBean
    AccountRepository accountRepository;

    @Test
    @WithUserDetails(
        value = "mai",
        userDetailsServiceBeanName = "accountDetailsService",
        setupBefore = TestExecutionEvent.TEST_EXECUTION
    )
    void accountIsLoadedFromStubbedRepository() throws Exception {
        // Stub repository inside @BeforeEach before the factory loads mai.
    }
}
```

`@MockitoBean` is available in newer Spring Framework versions; older Spring Boot projects may use `@MockBean`. Ensure the service bean has the exact expected name and stub the repository before `TEST_EXECUTION`. If the goal is querying a real database, an integration test with a test datasource is more appropriate.

## 11. When Multiple `UserDetailsService` Beans Exist

If the context has multiple services, the username must be found in the **selected source**:

```java
@Test
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "employeeUserDetailsService"
)
void loadsEmployee() {
    // mai must exist in the employee data source.
}

@Test
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "partnerUserDetailsService"
)
void loadsPartner() {
    // mai must exist in the partner data source.
}
```

Both stores may contain the same username, yet one service will not necessarily find the other's data. If the wrong bean is picked, the factory can throw `UsernameNotFoundException` even if the account exists in another source.

Name services clearly using `@Service("...")` or `@Bean(name = "...")`, then pass that exact name to `userDetailsServiceBeanName`. Do not confuse the bean name with a class name or a `@Qualifier` on another dependency.

## 12. Reactive Stack Considerations

`@WithUserDetails` is built around the synchronous `UserDetailsService` interface. In WebFlux, Spring Security uses the Reactor Context to propagate `SecurityContext`, and Spring Security Test's reactive listener supports security annotations when tests are properly integrated.

If the application still provides a synchronous `UserDetailsService` bean, the annotation can be used in Reactive tests when the required context and listeners are loaded. However, if the application only provides a `ReactiveUserDetailsService` returning `Mono<UserDetails>`, `@WithUserDetails`'s synchronous factory cannot invoke it automatically.

For reactive-only services:

- Use `WebTestClient` with `SecurityMockServerConfigurers.mockUser(...)` when you only need to simulate a user for authorization testing.
- Use `mockJwt()` when the endpoint expects a JWT principal.
- Write dedicated Reactive fixtures/helpers to construct contexts from `ReactiveUserDetailsService` if you need to test real user loading.
- Test `ReactiveAuthenticationManager` separately if you need to verify the authentication flow.

Never use `block()` to force a reactive service into synchronous execution just to make `@WithUserDetails` work.

## 13. Diagnostic Checklist When the User Does Not Exist in Time

When a test reports that the username could not be found, check in order:

1. **Bean:** is `userDetailsServiceBeanName` correct and is the bean present in the `ApplicationContext`?
2. **Data source:** is the service querying the same repository/database/tenant that the fixture seeded?
3. **Username:** does the value match letter case, whitespace, and normalization rules?
4. **Timing:** was the fixture created before `TEST_METHOD`, or only in `@BeforeEach` requiring `TEST_EXECUTION`?
5. **Transaction:** has data been flushed/committed when needed, and does the service read within the same transaction?
6. **Test slice:** were the service and its dependencies fully loaded?
7. **Listeners:** has the project customized `TestExecutionListener` ordering or security test listeners?

| Symptom | First Investigation Step |
| --- | --- |
| Fails right before `@BeforeEach` | Move fixture setup earlier or use `TEST_EXECUTION` if seeded in `@BeforeEach` |
| `UsernameNotFoundException` despite seeding | Check the selected bean, datasource, tenant, and transaction |
| `NoSuchBeanDefinitionException` | Check the test slice and bean name |
| Test passes alone but fails in the full suite | Check shared data, cleanup, and parallel tests |
| Service loads user yet HTTP returns `403` | Check authorities and endpoint policies |
| HTTP returns `401` | Check whether the request hits the authentication entry point and what identity is set |

## 14. Practice Exercise

Given an application with:

- `AccountDetailsService` implementing `UserDetailsService`.
- `AccountRepository.findByUsername(username)` reading from a test database.
- `GET /accounts/me` requiring `account:read`.
- A test creating account `mai` in `@BeforeEach`.

Complete the following:

1. Write a test with `@WithUserDetails("mai")` using the defaults. Observe when the factory runs and explain why the account may not exist yet.
2. Add `setupBefore = TestExecutionEvent.TEST_EXECUTION`; verify the service loads the principal after `@BeforeEach`.
3. Move fixture creation to `@Sql(executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD)` and compare with creating it in `@BeforeEach`.
4. Enable `@Transactional` and compare `save` vs. `saveAndFlush`; explain the difference between flush and commit.
5. Switch the selected bean to another `UserDetailsService`; test a case where the username exists only in the first source.
6. Use a nonexistent username and verify the error occurs during context setup, not as HTTP 401.
7. Write a separate login test checking an invalid password via `AuthenticationManager` or the authentication endpoint.

**Self-check question:** If fixtures are created in `@BeforeEach`, should you choose `TEST_METHOD` or `TEST_EXECUTION` for `@WithUserDetails`? **Typically `TEST_EXECUTION`**, because that point occurs after `@BeforeEach` and before the test method body. If data already exists from scripts or database seeding prior to the test method, the `TEST_METHOD` default can work.

## 15. Takeaway

`@WithUserDetails` calls `UserDetailsService.loadUserByUsername` when Spring Test sets up `SecurityContext`; the username must exist in the data source accessed by the chosen service **before that moment**. The default `TEST_METHOD` runs before `@BeforeEach`, so fixtures created in `@BeforeEach` usually require `setupBefore = TEST_EXECUTION`. You can seed earlier with `@Sql` or pre-initialized data, while paying attention to transactions, cleanup, and test slices. A missing-user error during setup is not HTTP `401`; likewise, loading `UserDetails` does not prove passwords were authenticated.
