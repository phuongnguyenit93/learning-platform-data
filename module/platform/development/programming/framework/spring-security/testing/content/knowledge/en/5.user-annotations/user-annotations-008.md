# Selecting a `UserDetailsService` by Bean Name When Multiple Beans Exist

## 1. Problem: Applications with Multiple Account Sources

A large application may manage several identity groups: internal employees, partners, customers, or operations accounts. Each group may use its own `UserDetailsService` implementation to load users and authorities. When testing with `@WithUserDetails`, passing only a username is sometimes not enough to tell Spring which service to call.

For example, suppose an application has two beans implementing `UserDetailsService`:

- `employeeUserDetailsService`: loads employee accounts.
- `partnerUserDetailsService`: loads partner accounts.

If a test writes `@WithUserDetails("mai")` while the `ApplicationContext` holds both beans, Spring cannot guess whether to look up `mai` in the employee store or the partner store. The **`userDetailsServiceBeanName`** attribute lets you specify the exact bean name to use.

This lesson belongs to the **User Annotations** chapter of the **SPRING_SECURITY_TESTING** module. The module focuses on verifying authentication, authorization, and real HTTP protection with `spring-security-test` on Servlet and Reactive stacks, using `MockMvc`, `WebTestClient`, `SecurityContext`, and mocked JWT/OAuth2/OIDC identities.

After this lesson, you will be able to:

- Explain how `@WithUserDetails` resolves the `UserDetailsService` bean.
- Select the right service via `userDetailsServiceBeanName` when multiple beans exist.
- Name beans using `@Service` or `@Bean` and reference those names in the annotation.
- Distinguish bean selection by name from resolution by type and `@Primary`.
- Prepare the test context and data so the service is invoked at the right time.
- Handle missing beans, duplicate bean types, missing usernames, or test slices lacking the service.

## 2. How `@WithUserDetails` Resolves the Service

`@WithUserDetails` resides in the package:

```java
import org.springframework.security.test.context.support.WithUserDetails;
```

Example specifying a bean name:

```java
@Test
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "employeeUserDetailsService"
)
void loadsEmployeeFromSelectedService() {
    // Loads mai through employeeUserDetailsService.
}
```

Spring Security Test uses `WithUserDetailsSecurityContextFactory` to create the context. The factory receives the `ApplicationContext`, resolves a `UserDetailsService` bean, calls `loadUserByUsername(value)`, and constructs a `SecurityContext` whose principal is the loaded `UserDetails`. Authorities are taken from that object.

```mermaid
flowchart TD
    A["@WithUserDetails(value='mai', userDetailsServiceBeanName='employeeUserDetailsService')"] --> B["WithUserDetailsSecurityContextFactory"]
    B --> C["ApplicationContext"]
    C --> D["Look up bean by name"]
    D --> E["employeeUserDetailsService"]
    E --> F["loadUserByUsername('mai')"]
    F --> G["UserDetails and authorities"]
    G --> H["Authenticated Authentication"]
    H --> I["Test SecurityContext"]
```

Two resolution modes:

| Declaration | Service Selection |
| --- | --- |
| `userDetailsServiceBeanName` omitted | Resolves a bean by type `UserDetailsService` in the `ApplicationContext` |
| `userDetailsServiceBeanName = "employeeUserDetailsService"` passed | Looks up the bean by that name; that bean must implement `UserDetailsService` |

If only one matching bean exists, you can omit the name. When multiple beans exist, specifying the name makes the test's intent explicit and avoids relying on default selection.

Key attributes:

| Attribute | Default | Meaning |
| --- | --- | --- |
| `value` | `"user"` | Username passed to `loadUserByUsername` |
| `userDetailsServiceBeanName` | `""` | Empty means resolve service by type; non-empty looks up the bean by name |
| `setupBefore` | `TestExecutionEvent.TEST_METHOD` | Sets up the context before `@BeforeEach` |

## 3. Naming Beans for the Annotation to Use

### 3.1. Using `@Service("...")`

You can assign an explicit bean name directly on the implementation:

```java
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.stereotype.Service;

@Service("employeeUserDetailsService")
class EmployeeUserDetailsService implements UserDetailsService {

    @Override
    public UserDetails loadUserByUsername(String username) {
        // Look up employee in the internal data store.
        // Return UserDetails or throw UsernameNotFoundException.
    }
}
```

Another service can use its own name:

```java
@Service("partnerUserDetailsService")
class PartnerUserDetailsService implements UserDetailsService {

    @Override
    public UserDetails loadUserByUsername(String username) {
        // Look up partner account in its separate data source.
    }
}
```

Tests select the exact implementation:

```java
@Test
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "employeeUserDetailsService"
)
void loadsEmployeeAccount() {
    // ...
}

@Test
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "partnerUserDetailsService"
)
void loadsPartnerAccount() {
    // ...
}
```

Both services may accept the username `mai` yet return different principals and permissions. The bean name lets the test specify which identity source it intends to verify.

### 3.2. Using `@Bean`

When registering services via Java configuration, the `@Bean` method name is the default bean name:

```java
@Configuration
class UserDetailsConfiguration {

    @Bean
    UserDetailsService employeeUserDetailsService(
            EmployeeRepository repository) {
        return username -> repository.findByUsername(username)
                .map(EmployeePrincipal::from)
                .orElseThrow(() ->
                        new UsernameNotFoundException("Employee not found"));
    }

    @Bean(name = "partnerUserDetailsService")
    UserDetailsService partnerService(PartnerRepository repository) {
        return username -> repository.findByUsername(username)
                .map(PartnerPrincipal::from)
                .orElseThrow(() ->
                        new UsernameNotFoundException("Partner not found"));
    }
}
```

In this example, the first bean is named `employeeUserDetailsService` from its method name; the second bean is named `partnerUserDetailsService` via the `name` attribute. You can reference them in `@WithUserDetails` using those exact names.

When aliases exist, Spring allows resolving via registered alias names. However, in tests prefer canonical, clear, and stable bean names, avoiding reliance on auto-generated class-derived names or refactoring `@Bean` method names.

## 4. How Selecting by Bean Name Differs from Resolution by Type

When no bean name is passed, the factory must obtain a `UserDetailsService` bean from the `ApplicationContext`. If only one implementation exists, resolution by type is unambiguous. If multiple implementations exist, Spring throws `NoUniqueBeanDefinitionException` unless the configuration designates a preferred candidate such as `@Primary`.

| `ApplicationContext` Configuration | Annotation Without Bean Name | Annotation With Bean Name |
| --- | --- | --- |
| One `UserDetailsService` | Resolves uniquely | Can use that bean's name |
| Two services, no `@Primary` | Ambiguous, typically fails type resolution | Selects the exact named bean |
| Two services, one `@Primary` bean | Picks the primary bean | Still selects the bean by the specified name |
| No service in context | Cannot resolve | Cannot find the named bean |
| Nonexistent bean name | Not applicable | Bean-not-found error |

### When to Use `@Primary`?

If the application genuinely has a default service for most authentication flows, you can mark it:

```java
@Primary
@Service("employeeUserDetailsService")
class EmployeeUserDetailsService implements UserDetailsService {
    // ...
}
```

Then type resolution for `UserDetailsService` can select the primary bean. Even so, tests checking a specific account source should still specify `userDetailsServiceBeanName`. `@Primary` describes the `ApplicationContext`'s default candidate; it does not replace the explicit intent of a test case targeting a different service.

### Does `@Qualifier` Automatically Select a Service for the Annotation?

`@Qualifier` is useful when Spring injects a dependency into a constructor or field:

```java
@Service
class AccountFacade {
    AccountFacade(
            @Qualifier("employeeUserDetailsService")
            UserDetailsService userDetailsService) {
        // ...
    }
}
```

However, `@WithUserDetails` does not inspect `@Qualifier` annotations on the test class's fields or constructors to pick a bean. If the annotation needs a specific implementation, declare it directly:

```java
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "employeeUserDetailsService"
)
```

## 5. Complete Example: Two `UserDetailsService` Beans in the Same Context

Suppose an application manages both employees and partners. Both stores may share the same username yet grant different permissions:

| Account Source | Username | Principal | Authorities |
| --- | --- | --- | --- |
| Employee | `mai` | `EmployeePrincipal` | `report:read`, `ROLE_EMPLOYEE` |
| Partner | `mai` | `PartnerPrincipal` | `partner:read` |

### 5.1. Two Services

```java
@Service("employeeUserDetailsService")
class EmployeeUserDetailsService implements UserDetailsService {

    private final EmployeeRepository repository;

    EmployeeUserDetailsService(EmployeeRepository repository) {
        this.repository = repository;
    }

    @Override
    public UserDetails loadUserByUsername(String username) {
        Employee employee = repository.findByUsername(username)
                .orElseThrow(() ->
                        new UsernameNotFoundException("Employee not found"));

        return EmployeePrincipal.from(employee);
    }
}
```

```java
@Service("partnerUserDetailsService")
class PartnerUserDetailsService implements UserDetailsService {

    private final PartnerRepository repository;

    PartnerUserDetailsService(PartnerRepository repository) {
        this.repository = repository;
    }

    @Override
    public UserDetails loadUserByUsername(String username) {
        Partner partner = repository.findByUsername(username)
                .orElseThrow(() ->
                        new UsernameNotFoundException("Partner not found"));

        return PartnerPrincipal.from(partner);
    }
}
```

`EmployeePrincipal` and `PartnerPrincipal` are the application's custom `UserDetails` implementations. The example assumes each repository returns an `Optional` and the `from` factory maps the entity to a principal with the corresponding authorities.

### 5.2. Tests Selecting Each Service

```java
@SpringBootTest
class MultipleUserDetailsServiceTest {

    @Test
    @WithUserDetails(
        value = "mai",
        userDetailsServiceBeanName = "employeeUserDetailsService"
    )
    void loadsEmployeePrincipal() {
        Object principal = SecurityContextHolder.getContext()
                .getAuthentication()
                .getPrincipal();

        assertThat(principal).isInstanceOf(EmployeePrincipal.class);
        assertThat(((EmployeePrincipal) principal).getUsername())
                .isEqualTo("mai");
    }

    @Test
    @WithUserDetails(
        value = "mai",
        userDetailsServiceBeanName = "partnerUserDetailsService"
    )
    void loadsPartnerPrincipal() {
        Object principal = SecurityContextHolder.getContext()
                .getAuthentication()
                .getPrincipal();

        assertThat(principal).isInstanceOf(PartnerPrincipal.class);
        assertThat(((PartnerPrincipal) principal).getUsername())
                .isEqualTo("mai");
    }
}
```

This example focuses on the bean-selection mechanism; in a real project, `@SpringBootTest` must load both services, repositories, and data containing username `mai` in both sources. If fixtures are created in `@BeforeEach`, select the appropriate context setup timing as shown in Section 7.

## 6. Integrating with `MockMvc`: Proving the Wrong Service Changes Permissions

We can verify not only the principal type but also HTTP access permissions. Suppose the reports endpoint requires `report:read`, while the partner endpoint requires `partner:read`.

```java
@RestController
class DirectoryController {

    @GetMapping("/employee/reports")
    String employeeReports() {
        return "employee-reports";
    }

    @GetMapping("/partner/records")
    String partnerRecords() {
        return "partner-records";
    }
}
```

```java
@Configuration
class DirectorySecurityConfig {

    @Bean
    SecurityFilterChain directoryFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/employee/reports")
                    .hasAuthority("report:read")
                .requestMatchers("/partner/records")
                    .hasAuthority("partner:read")
                .anyRequest().denyAll()
        );
        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

Tests:

```java
@SpringBootTest
@AutoConfigureMockMvc
class DirectoryControllerSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithUserDetails(
        value = "mai",
        userDetailsServiceBeanName = "employeeUserDetailsService"
    )
    void employeeCanReadReportsButNotPartnerRecords() throws Exception {
        mockMvc.perform(get("/employee/reports"))
                .andExpect(status().isOk());

        mockMvc.perform(get("/partner/records"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithUserDetails(
        value = "mai",
        userDetailsServiceBeanName = "partnerUserDetailsService"
    )
    void partnerCanReadRecordsButNotEmployeeReports() throws Exception {
        mockMvc.perform(get("/partner/records"))
                .andExpect(status().isOk());

        mockMvc.perform(get("/employee/reports"))
                .andExpect(status().isForbidden());
    }
}
```

Both tests use the same username yet select two different beans. This demonstrates why bean names matter: **a username does not necessarily uniquely identify an identity source in a multi-domain user system**.

## 7. Service Invocation Timing and Test Data

`@WithUserDetails` needs to invoke `loadUserByUsername` during test preparation. The `setupBefore` attribute determines this timing:

| Value | Context Setup Timing |
| --- | --- |
| `TestExecutionEvent.TEST_METHOD` | Default; before JUnit's `@BeforeEach` phase |
| `TestExecutionEvent.TEST_EXECUTION` | After `@BeforeEach`, right before the test method body |

If the account already exists in the test database, the default is usually fine. If the test creates data inside `@BeforeEach`, choose `TEST_EXECUTION`:

```java
@Test
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "employeeUserDetailsService",
    setupBefore = TestExecutionEvent.TEST_EXECUTION
)
void loadsUserAfterFixtureIsPrepared() {
    // Fixture from @BeforeEach has already been created before the service is called.
}
```

Data seeding example:

```java
@BeforeEach
void setUp() {
    employeeRepository.save(new Employee(
            "mai",
            "{noop}test-only-password",
            Set.of("report:read")
    ));
}
```

This is test data only. The `{noop}...` string is not how passwords should be stored in production. If the service only needs to load `UserDetails`, the fixture's password is never passed through `PasswordEncoder` for authentication; use safe dummy values and never reuse real secrets.

### Transaction Notes

If the test uses `@Transactional`, fixtures may be rolled back after each test. Ensure the repository has flushed or the transaction can read data created by `@BeforeEach`. With `TEST_METHOD`, the factory runs before `@BeforeEach`, so data seeded only in `@BeforeEach` will not exist yet when the service is called.

If seeding with `@Sql`, the data script must run before `@WithUserDetails` sets up the context. Verify listener ordering and transaction settings in your project; do not assume every script runs ahead of every test execution listener.

## 8. Bean Names Across Test Context Types

A bean name can only be resolved if the bean is present in the **`ApplicationContext` running the test**. A bean existing in the production application does not mean every test slice loads that bean.

| Test Type | Common Situation | How to Handle |
| --- | --- | --- |
| `@SpringBootTest` | Loads a broader application context, including services/repositories per config | Suitable for testing real services with data |
| `@WebMvcTest` | Loads only the MVC slice; user services may not be loaded automatically | Use `@Import` to bring in the service and needed dependencies, or use a dedicated test context |
| `@DataJpaTest` | Focuses on repositories/JPA, does not configure full web security | Suitable for repository testing; if using the annotation, ensure the service bean is present |
| Custom `@ContextConfiguration` | Only declared configurations are loaded | Include the bean with the exact name in the test context |

Example when using an MVC slice:

```java
@WebMvcTest(DirectoryController.class)
@Import({
    DirectorySecurityConfig.class,
    EmployeeUserDetailsService.class,
    PartnerUserDetailsService.class
})
class DirectoryControllerSliceTest {
    // Must provide/mock EmployeeRepository and PartnerRepository.
}
```

In projects using Spring Boot 3.4 or later, `@MockitoBean` can replace repository dependencies with mocks; older versions typically use `@MockBean`. The key requirement is that the selected service actually exists as a bean in the slice with its dependencies available. If your goal is querying a real database, `@SpringBootTest` with a test database is usually more appropriate.

### Reactive Applications

`@WithUserDetails` is designed to invoke the synchronous `UserDetailsService` interface. If a WebFlux application still has a synchronous `UserDetailsService` bean, the annotation can be used in Reactive tests when Spring Security Test has registered the listener that transfers the security context into the Reactor Context. However, if the application provides only `ReactiveUserDetailsService` (returning `Mono<UserDetails>`), `@WithUserDetails`'s factory cannot invoke that bean automatically.

For reactive-only applications, use `WebTestClient` with `SecurityMockServerConfigurers.mockUser(...)` to simulate an identity when testing authorization, or write dedicated fixtures/tests for `ReactiveUserDetailsService` and `ReactiveAuthenticationManager` to test real user loading and authentication. Never block a reactive stream with `block()` just to satisfy a synchronous annotation.

## 9. Distinguishing Bean Names from Class Names and Qualifiers

Three concepts are often confused:

| Concept | Example | Used Directly in `userDetailsServiceBeanName`? |
| --- | --- | --- |
| Bean name | `employeeUserDetailsService` | Yes |
| Class name | `EmployeeUserDetailsService` | No, unless it happens to match the bean name |
| Interface name | `UserDetailsService` | No; that is the type used for type-based resolution |
| Dependency injection qualifier | `@Qualifier("employeeUserDetailsService")` | No; the annotation requires the bean's own name |

When `@Service` is used without an argument, Spring typically generates a bean name using component naming rules, such as `employeeUserDetailsService`. However, refactoring the class name can change the auto-generated name. For important tests, an explicit bean name is more stable:

```java
@Service("employeeUserDetailsService")
class EmployeeUserDetailsService implements UserDetailsService {
    // ...
}
```

Then use that exact string:

```java
@WithUserDetails(
    value = "mai",
    userDetailsServiceBeanName = "employeeUserDetailsService"
)
```

Do not pass a class name or package name into this attribute.

## 10. Limitation: `@WithUserDetails` Does Not Run the Authentication Flow

Even though it calls a real `UserDetailsService`, `@WithUserDetails` **does not** invoke `AuthenticationManager` or `AuthenticationProvider` to check passwords. The factory takes the `UserDetails` and builds an authentication for the test. Therefore:

| Aspect | Verified by `@WithUserDetails`? |
| --- | --- |
| Selecting the right `UserDetailsService` bean | Yes |
| Calling `loadUserByUsername` with the declared username | Yes |
| Custom principal and authorities returned by the service | Yes |
| Endpoint allowed/denied with those authorities | Yes, provided the real security chain is applied |
| Input password matches password hash | No |
| `PasswordEncoder.matches` is invoked | No |
| Authentication provider handling of disabled/locked accounts | No |
| JWT signature, issuer, audience, or expiry verified | No |

If you need to verify login, submit credentials to the endpoint or invoke the real authentication flow in an integration test. If you need to test JWTs, use mock JWTs for authorization and separately test `JwtDecoder`/converters or Resource Server configuration for token validation.

## 11. Common Errors and How to Diagnose Them

| Error | Cause | How to Fix |
| --- | --- | --- |
| `NoUniqueBeanDefinitionException` | Multiple `UserDetailsService` beans and no single default candidate | Pass `userDetailsServiceBeanName` |
| `NoSuchBeanDefinitionException` | Wrong bean name or bean is absent from test context | Check `@Service`/`@Bean` name and test configuration |
| `UsernameNotFoundException` | Selected service cannot find the username in that data source | Check test data and ensure the right account domain |
| Test fails before running the method body | Factory failed to build `SecurityContext` | Read the setup stack trace; do not treat it as HTTP 401 |
| Wrong principal loaded for the same username | Wrong service bean selected | Specify the bean name and assert the principal type |
| `@Qualifier` does not resolve annotation ambiguity | Factory does not read qualifiers from test fields/constructors | Use `userDetailsServiceBeanName` |
| Bean exists in production but missing in `@WebMvcTest` | MVC slice does not load services | Import the bean and provide its dependencies |
| Fixture in `@BeforeEach` does not exist when service runs | Using default `TEST_METHOD` | Choose `TEST_EXECUTION` |
| Authorities do not match expectations | Service maps permissions from data using a different convention | Assert `getAuthorities()` after loading |
| Assuming password was verified | Confusing principal loading with `AuthenticationManager` | Write dedicated tests for the login process |

When debugging, follow this order: **can the bean name be resolved → which service is called → does the username exist in that source → what principal and authorities are returned → does the request traverse the security chain under test**. This sequence usually pinpoints the root cause faster than changing annotations at random.

## 12. Practice Exercise

An application has two user domains:

- Employee: bean `employeeUserDetailsService`, username `linh`, authority `report:read`.
- Partner: bean `partnerUserDetailsService`, username `linh`, authority `partner:read`.

Endpoints:

- `GET /employee/reports` requires `report:read`.
- `GET /partner/records` requires `partner:read`.

Complete the following:

1. Declare two `UserDetailsService` beans with explicit names.
2. Write a test `@WithUserDetails(value = "linh", userDetailsServiceBeanName = "employeeUserDetailsService")`; verify the employee principal and the reports endpoint.
3. Write a test selecting `partnerUserDetailsService`; confirm the same username yields a principal and authority belonging to the partner domain.
4. Remove the bean name attribute when the context has both services and observe the resolution error; then add `@Primary` to the default service and compare.
5. Place `@WithUserDetails` on the class, then override it on one method using the other bean.
6. Seed data in `@BeforeEach` and compare `TEST_METHOD` against `TEST_EXECUTION`.
7. Create a username that exists only in the employee store while selecting the partner service; explain why the error occurs during context setup instead of returning HTTP 401.
8. Write a separate login test verifying wrong passwords; do not use `@WithUserDetails` as evidence of password verification.

**Self-check question:** If both beans can find username `linh`, does `@WithUserDetails("linh")` guarantee loading the employee principal? **No.** When multiple beans of the same type exist, specify the bean with `userDetailsServiceBeanName` or configure a single default bean according to Spring's resolution rules.

## 13. Takeaway

`@WithUserDetails` uses a `UserDetailsService` in the `ApplicationContext` to load a principal and authorities by username. When multiple implementations exist, give beans clear names via `@Service("...")` or `@Bean(name = "...")`, then specify `userDetailsServiceBeanName` in the annotation. Do not confuse bean names with class names or `@Qualifier`; if fixtures are created in `@BeforeEach`, consider `setupBefore = TEST_EXECUTION`. This mechanism verifies user loading and authorization once the context is built, but does not replace tests for password authentication, `AuthenticationManager`, or a JWT decoder.
