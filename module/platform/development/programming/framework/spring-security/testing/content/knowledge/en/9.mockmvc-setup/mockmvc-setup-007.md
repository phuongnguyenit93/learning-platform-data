# Security Integration Testing with @SpringBootTest and @AutoConfigureMockMvc

## Lesson Objectives

In the **SPRING_SECURITY_TESTING** module, you verify authentication, authorization, and HTTP protection with spring-security-test on Servlet and Reactive applications. This lesson focuses on combining **@SpringBootTest** with **@AutoConfigureMockMvc** to test security inside the full application context of a Spring Boot application.

After this lesson, you will be able to:

1. Distinguish the roles of **@SpringBootTest** and **@AutoConfigureMockMvc**.
2. Understand how requests pass through servlet filters and Spring Security before reaching controllers.
3. Write integration tests for public endpoints, endpoints requiring login, roles, authorities, and CSRF.
4. Choose the right way to create a test user: **@WithMockUser**, **@WithUserDetails**, or real login credentials.
5. Identify the limits of MockMvc and know when starting a real HTTP server is necessary.
6. Handle test configuration, multiple SecurityFilterChains, and common errors when loading the application context.

The examples use Spring Boot 3.x, Spring Security 6.x, Java 17+, and JUnit Jupiter. Use dependency versions compatible with the Spring Boot version managed by your project.

## 1. How Do the Two Annotations Work Together?

**@SpringBootTest** initializes the application context according to the Spring Boot application's configuration. Spring Boot locates the main configuration class, typically annotated with **@SpringBootApplication**, then loads beans and auto-configurations suitable for the test environment.

With its default configuration, **@SpringBootTest** uses the **MOCK** web environment for Servlet applications. Spring creates a web application context with simulated web components, without opening an HTTP port or starting an embedded server to accept network connections.

**@AutoConfigureMockMvc** instructs Spring Boot to configure **MockMvc** from that web application context. MockMvc sends simulated requests through Spring MVC and can run the servlet filters registered in the context. The **addFilters** attribute defaults to **true**, so filters such as Spring Security normally participate in request processing.

The two annotations address two different parts:

| Component | Responsibility |
| --- | --- |
| **@SpringBootTest** | Creates the application context with the application's configuration and beans |
| **@AutoConfigureMockMvc** | Creates MockMvc to send simulated requests into the application |
| **spring-security-test** | Provides post-processors and annotations to create mocked authentication, CSRF, JWT, or OAuth2 |
| **MockMvc** | Dispatches requests and asserts status, headers, cookies, body, or forwarding outcomes |

Basic request flow:

~~~mermaid
flowchart TD
    A["@SpringBootTest"] --> B["ApplicationContext"]
    C["@AutoConfigureMockMvc"] --> D["MockMvc"]
    B --> D
    D --> E["Servlet filters"]
    E --> F["FilterChainProxy"]
    F --> G["Matching SecurityFilterChain"]
    G --> H["DispatcherServlet"]
    H --> I["Controller and service"]
    I --> J["Simulated HTTP response"]
    G --> K["401 / 403 or redirect"]
~~~

If a security filter rejects the request, the controller may never be invoked. Therefore, tests that merely call controller methods directly cannot replace MockMvc request tests when the goal is verifying HTTP security.

A full application context also does not mean every external system is automatically available. Database connections, message brokers, payment services, or third-party APIs still require appropriate test configuration.

## 2. Preparing Dependencies

Servlet applications normally have runtime dependencies for web and security. Tests require Spring Boot Test and Spring Security Test.

Maven example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

When using Spring Boot dependency management, you do not need to specify versions manually for BOM-managed dependencies. The **spring-security-test** dependency must be compatible with the Spring Security version in the application.

If the project already has the web and security starters, simply add any missing test dependencies. Do not simultaneously add Spring Framework or Spring Security versions that differ from the version set managed by Spring Boot.

## 3. Setting Up Security Policy in the Application

Suppose the application has three rules:

- GET **/api/public** allows anonymous access.
- GET **/api/admin** requires role ADMIN.
- POST **/api/articles** requires authority ARTICLE_WRITE and a valid CSRF token.

Servlet configuration:

~~~java
@Configuration
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/admin").hasRole("ADMIN")
                .requestMatchers(HttpMethod.POST, "/api/articles")
                    .hasAuthority("ARTICLE_WRITE")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

The configuration above keeps Spring Security's default CSRF protection. HTTP Basic is enabled so the example has an entry point returning 401 when an anonymous request accesses a login-protected resource.

The controller can be implemented as follows:

~~~java
@RestController
@RequestMapping("/api")
public class ArticleController {

    private final ArticleService articleService;

    public ArticleController(ArticleService articleService) {
        this.articleService = articleService;
    }

    @GetMapping("/public")
    public String publicInfo() {
        return "public";
    }

    @GetMapping("/admin")
    public String adminInfo() {
        return "admin";
    }

    @PostMapping("/articles")
    public ResponseEntity<Void> createArticle() {
        articleService.create();
        return ResponseEntity.status(HttpStatus.CREATED).build();
    }
}
~~~

The service is a regular application bean:

~~~java
@Service
public class ArticleService {

    public void create() {
        // Perform business logic for creating an article.
    }
}
~~~

In a real project, the service may call repositories or other systems. When using **@SpringBootTest**, those beans are also initialized according to the active configuration. You need to decide which dependencies use real implementations and which should be replaced with test beans or mocks.

## 4. Writing Integration Tests with MockMvc

Place the test in a package where the main Spring Boot configuration class can be discovered. Example:

~~~java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class ArticleSecurityIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void anonymousCanReadPublicEndpoint() throws Exception {
        mockMvc.perform(get("/api/public"))
            .andExpect(status().isOk())
            .andExpect(content().string("public"));
    }

    @Test
    void anonymousCannotReadAdminEndpoint() throws Exception {
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(roles = "VIEWER")
    void authenticatedUserWithoutAdminRoleIsForbidden()
            throws Exception {
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanReadAdminEndpoint() throws Exception {
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isOk())
            .andExpect(content().string("admin"));
    }

    @Test
    @WithMockUser(authorities = "ARTICLE_WRITE")
    void writerCanCreateArticleWithCsrf() throws Exception {
        mockMvc.perform(post("/api/articles").with(csrf()))
            .andExpect(status().isCreated());
    }

    @Test
    @WithMockUser(authorities = "ARTICLE_WRITE")
    void writerCannotCreateArticleWithoutCsrf() throws Exception {
        mockMvc.perform(post("/api/articles"))
            .andExpect(status().isForbidden());
    }
}
~~~

Commonly used static imports:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

In addition, the test class needs the corresponding imports for **SpringBootTest**, **AutoConfigureMockMvc**, **Autowired**, **Test**, **WithMockUser**, and **MockMvc**. If the test uses **csrf()**, import the request post-processor as shown in the example.

Expected results:

| Request | Identity in test | Result | What is verified |
| --- | --- | --- | --- |
| GET /api/public | Anonymous | 200 | `permitAll` rule |
| GET /api/admin | Anonymous | 401 | HTTP Basic authentication entry point |
| GET /api/admin | VIEWER | 403 | Authenticated but missing ROLE_ADMIN |
| GET /api/admin | ADMIN | 200 | ADMIN role accepted |
| POST /api/articles | ARTICLE_WRITE and valid CSRF | 201 | Both authority and CSRF valid |
| POST /api/articles | ARTICLE_WRITE, no CSRF | 403 | CSRF filter rejects request |

The statuses in the table depend on application configuration. With form login, an anonymous request may receive a 302 redirect to the login page instead of 401. A custom access denied handler can also alter the response. Assert against the HTTP contract the application actually exposes.

### Why Keep Filters Enabled?

**@AutoConfigureMockMvc(addFilters = true)** ensures filters in the application context are added to MockMvc. This setting is required when testing Spring Security via HTTP requests.

If **addFilters = false** is set, MockMvc skips registered filters. Requests can reach the controller without passing through the security filter chain. Such a test can be useful when only checking controller mapping or responses, yet cannot prove that authorization, authentication, or CSRF is working.

## 5. Distinguishing Authentication Testing and Authorization Testing

A test using **@WithMockUser** typically checks authorization. Spring Security Test creates a mocked Authentication with the declared username, roles, or authorities and places it into SecurityContext for the duration of the test.

Example:

~~~java
@Test
@WithMockUser(username = "alice", roles = "ADMIN")
void adminCanAccessProtectedEndpoint() throws Exception {
    mockMvc.perform(get("/api/admin"))
        .andExpect(status().isOk());
}
~~~

This approach does not call UserDetailsService to look up a user, does not verify passwords, and does not run the real login workflow. It answers the question: given an authenticated principal with the ADMIN permission, does the policy allow the request?

There are three common approaches:

| How identity is created | Mechanism | Suitable for |
| --- | --- | --- |
| **@WithMockUser** | Creates a mocked Authentication with username, roles, or authorities | Testing authorization |
| **@WithUserDetails** | Loads UserDetails from UserDetailsService and builds SecurityContext | Testing policy with a user present in the user store |
| **httpBasic()** or submitting form login | Sends credentials through the real login filter | Testing AuthenticationManager, providers, and password encoder |

Example using HTTP Basic to run through the authentication filter:

~~~java
@Test
void validCredentialsCanAccessAdminEndpoint() throws Exception {
    mockMvc.perform(get("/api/admin")
            .with(httpBasic("admin-test", "test-password")))
        .andExpect(status().isOk());
}
~~~

This test only succeeds when the user **admin-test** exists in the user store used by the test configuration, the password matches, and the user has the ADMIN role. Declare such data in a test profile or test fixture. Do not put real environment credentials in test source code.

If you want to load a user via UserDetailsService, you can use:

~~~java
@Test
@WithUserDetails("admin-test")
void configuredAdminUserCanAccessEndpoint() throws Exception {
    mockMvc.perform(get("/api/admin"))
        .andExpect(status().isOk());
}
~~~

**@WithUserDetails** verifies that the user can be loaded from UserDetailsService, yet still does not pass a password through the authentication filter. When you need to verify the password encoder or AuthenticationProvider, send credentials through the actual login mechanism.

## 6. Testing JWT, OAuth2, and OIDC in the Application Context

For a JWT resource server, Spring Security Test provides the **jwt()** request post-processor to create JWT authentication for the request:

~~~java
@Test
void reportReaderCanAccessReportEndpoint() throws Exception {
    mockMvc.perform(get("/api/reports")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
        .andExpect(status().isOk());
}
~~~

The example requires static-importing **jwt()** and importing **SimpleGrantedAuthority**. The illustrative route assumes the **SCOPE_reports.read** authority is required.

The **jwt()** post-processor creates authentication in the test. It does not send a bearer token through the decoder to check signature, issuer, audience, or expiration. Thus, this test is useful for checking authorization based on set claims or authorities, yet does not prove the JWT decoder verifies tokens properly.

To test the decoder, configure the decoder with test-specific keys and issuer, generate a valid test token, send an Authorization header of type Bearer, and let the filter chain process the token like a real request.

For OAuth2 Login and OIDC, Spring Security Test has **oauth2Login()** and **oidcLogin()** post-processors to create mocked login principals. They are suitable for checking authorization after a user has logged in. They do not replace tests for redirects, authorization code exchange, token endpoint communication, or ID Token signature verification with a real identity provider.

When the application configuration references OAuth2 client or JWT decoder beans, the application context still needs those beans to start. Test configurations or appropriate mock beans can supply dependencies; the choice depends on whether the test checks policy or real authentication integration.

## 7. Controlling the Application Context for the Test Environment

**@SpringBootTest** loads application configuration according to active profiles and properties. Several common declarations:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK,
    properties = {
        "app.audit.enabled=false",
        "app.remote-service.base-url=http://localhost"
    }
)
@AutoConfigureMockMvc
@ActiveProfiles("test")
class ArticleSecurityIntegrationTest {
}
~~~

Only declare properties that the application actually uses. **@ActiveProfiles("test")** expects the project to have corresponding configuration, such as application-test.yml or profile-conditional beans.

If the test needs an explicit application configuration class, use the **classes** attribute:

~~~java
@SpringBootTest(classes = Application.class)
@AutoConfigureMockMvc
class ApplicationSecurityTest {
}
~~~

This is useful when the test's package does not sit under the package containing the main configuration class, or when the project has multiple application configuration classes preventing Spring from uniquely determining which one to use.

### Databases and External Services

A full application context may initialize repositories, connection pools, HTTP clients, message listeners, and other integration beans. If those beans require external infrastructure, prepare an appropriate test environment:

- Use a dedicated test database, an embedded database, or Testcontainers.
- Provide connection properties via a test profile or **@DynamicPropertySource**.
- Use mock beans for external services when the test does not target communication with those services.
- Disable schedulers or background consumers in tests if they are outside the test's objective.
- Use reproducible test data so tests do not depend on execution order.

With Spring Framework 6.2+, you can use **@MockitoBean** to replace a bean in the application context with a Mockito mock:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ArticleSecurityIntegrationTest {

    @MockitoBean
    ExternalCatalogClient externalCatalogClient;

    @Autowired
    MockMvc mockMvc;
}
~~~

**@MockitoBean** resides in the **org.springframework.test.context.bean.override.mockito** package. On older Spring Boot/Spring Framework versions, projects may be using Spring Boot's **@MockBean**. Choose the annotation compatible with the version in use.

Replacing an external client with a mock still lets the test run with a broad application context, yet the real client's behavior is not verified. If you mock a service that has method security, calls go to the mock instead of the Spring-proxied implementation; in that case the test does not verify the method-protection interceptor on the real bean.

### Context Caching and Execution Time

Spring Test can reuse the application context across test classes with compatible configurations. This reduces startup time, yet bean or configuration changes across classes can force context recreation.

Avoid adding **@DirtiesContext** to every test out of habit. This annotation forces evicting the context from the cache after the test and can slow down the suite. Only use it when a test genuinely mutates context state so it cannot be safely reused.

## 8. Testing SecurityFilterChains and Servlet Filters

An application may declare multiple **SecurityFilterChain**s, for instance one chain for APIs and one chain for admin pages. Spring Security uses matchers and chain ordering to select the right configuration for each request.

Example:

~~~java
@Bean
@Order(1)
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasAuthority("API_ACCESS"))
        .httpBasic(Customizer.withDefaults())
        .build();
}

@Bean
@Order(2)
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
~~~

In this example, requests under **/api/** are handled by the first chain. Other requests are evaluated by the second chain. Chains do not automatically merge all their rules into one shared policy.

When testing multiple chains, send requests to URLs belonging to each matcher and verify their behaviors separately. If a request receives an unexpected response, check **securityMatcher**, **requestMatchers**, **@Order**, and which filter chain is actually selected.

MockMvc also runs other servlet filters registered in the application context when **addFilters** is enabled. For custom filters:

- Verify the filter is created and registered exactly once.
- Check filter ordering if the filter depends on SecurityContext or a request wrapper.
- Ensure the filter does not unintentionally call external services during tests.
- Verify requests pass through the filter using response assertions or observable side effects.

Do not disable all filters just to make tests pass quickly when the test's goal is HTTP security. If you need to test a controller alone, use a narrower test and clearly document that it does not cover the security filter chain.

## 9. Method Security in Integration Testing

Method security protects method invocations on Spring beans, for example via **@PreAuthorize**. The application configuration must enable method security:

~~~java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
~~~

Protected service:

~~~java
@Service
public class ReportService {

    @PreAuthorize("hasAuthority('REPORT_READ')")
    public String readReport() {
        return "report";
    }
}
~~~

With **@SpringBootTest**, the application's method security configuration is loaded alongside the application context if active profiles and config conditions allow. When a MockMvc request calls the controller and then the real service, the Spring proxy can enforce method authorization.

Example testing permissions through the endpoint:

~~~java
@Test
@WithMockUser(authorities = "REPORT_READ")
void userWithReportAuthorityCanReadReport() throws Exception {
    mockMvc.perform(get("/api/reports"))
        .andExpect(status().isOk());
}

@Test
@WithMockUser(authorities = "PROFILE_READ")
void userWithoutReportAuthorityCannotReadReport() throws Exception {
    mockMvc.perform(get("/api/reports"))
        .andExpect(status().isForbidden());
}
~~~

The tests above assume the controller invokes the real **ReportService** and the endpoint lets the request pass URL authorization. If the service is replaced with **@MockitoBean**, neither the method body nor the method-security interceptor on the real bean executes. Keep the real bean when the goal is verifying **@PreAuthorize** on the service.

Also distinguish URL authorization from method authorization. A request can pass the rule in SecurityFilterChain yet still be denied at the service due to missing authority. Conversely, a request rejected by filters never reaches the protected method.

## 10. What Does MockMvc Verify and What Does It Not Verify?

MockMvc simulates servlet request/response within the test process. It runs MVC dispatch and configured filters, making it well-suited to test:

- URL matchers, roles, authorities, and authentication entry points.
- CSRF, custom filters, and servlet security configuration.
- Controller mapping, binding, validation, and responses.
- Collaboration among controllers, services, and beans in the application context.

MockMvc does not open TCP connections and does not test an embedded server receiving requests over a network port. Nor does it verify TLS handshakes, reverse proxies, load balancers, or network configuration outside the application.

If you need to test the application over real HTTP, you can start the server with **@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)** and then use **TestRestTemplate** or **WebTestClient** to send requests to the dynamically assigned port. This kind of test additionally covers the embedded server and HTTP transport in the test environment.

| Need | Appropriate testing approach |
| --- | --- |
| One controller, few beans, fast feedback | **@WebMvcTest** |
| Security config and multiple application beans collaborating | **@SpringBootTest** + **@AutoConfigureMockMvc** |
| Embedded server, network port, and real HTTP | **@SpringBootTest(RANDOM_PORT)** with an HTTP client |
| WebFlux application | **WebTestClient** with reactive security config |

**@AutoConfigureMockMvc** is for Servlet MVC applications. For Reactive WebFlux applications, use **WebTestClient**, **SecurityWebFilterChain**, and the corresponding reactive test configurations. Do not use MockMvc to conclude that a reactive security filter chain works properly.

## 11. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Direction to check |
| --- | --- | --- |
| Application context fails to start | Missing property, unavailable database, or bean depends on external service | Read the root cause in bean creation error; configure test profile and infrastructure |
| Public request returns 401 | Request matches a different chain or permitAll rule not loaded | Check matchers, SecurityFilterChain order, and active config |
| Anonymous request gets 302 instead of 401 | Application uses form login or redirect entry point | Assert according to the application's authentication entry point |
| User with role still gets 403 | Wrong role prefix, authority, or selected chain | Compare hasRole vs. hasAuthority and authorities in Authentication |
| POST gets 403 despite having authority | Missing or invalid CSRF token | Add csrf() for valid case; keep missing-token case to verify rejection |
| Request that should be blocked succeeds | Filters disabled, matcher does not match, or request hits another chain | Verify addFilters, securityMatcher, requestMatchers, and @Order |
| @WithMockUser fails to test login | Annotation creates mocked Authentication | Send credentials through login filter or use appropriate provider test |
| JWT test passes yet real token fails | jwt() skips token decoding | Send test bearer token through real decoder |
| Method security does not deny | @EnableMethodSecurity not enabled or service mocked/self-instantiated | Invoke Spring-managed real bean and inspect proxy config |
| Single test passes, full suite fails | Shared data or unisolated test state | Make tests independent; initialize and clean data deterministically |

### Checklist Before Trusting Results

1. Is the test loading the application's right Spring Boot configuration class?
2. Do profiles and properties in the test match the environment you intend to verify?
3. Does **@AutoConfigureMockMvc** have filters enabled?
4. Does the request enter the right **SecurityFilterChain**?
5. Is the test mocking Authentication or actually running the authentication mechanism?
6. Do the test cases include both allowed and denied access?
7. Do POST, PUT, PATCH, or DELETE check CSRF per policy?
8. Is a service needing method security a real Spring-proxied bean?
9. Are databases and external services isolated via test configuration?

## 12. Practice Exercises

**Exercise 1 — Test the full request pipeline.** Use **@SpringBootTest** and **@AutoConfigureMockMvc** to test one public endpoint and one endpoint requiring login. Observe responses when the request is anonymous and when an authenticated user is present.

**Exercise 2 — Roles and authorities.** Create an endpoint requiring ADMIN and an endpoint requiring authority ARTICLE_WRITE. Write sufficient-permission, insufficient-permission, and anonymous cases. Explain the difference between **hasRole** and **hasAuthority**.

**Exercise 3 — Real authentication.** Create a user dedicated to the test profile. Use HTTP Basic or form login to submit credentials through the login filter. Test both valid and invalid credentials; compare with tests using **@WithMockUser**.

**Exercise 4 — CSRF.** Write a POST request with the appropriate authority but without a CSRF token, then add the token with **csrf()**. Explain why having business permission alone is not enough for a state-changing request to be accepted.

**Exercise 5 — Multiple SecurityFilterChains.** Create a dedicated chain for **/api/** and a chain for remaining URLs. Write tests for both URL groups to verify matchers and chain ordering.

**Exercise 6 — Method security.** Enable **@EnableMethodSecurity**, put **@PreAuthorize** on a service, and call the service through a controller. Compare outcomes when using the real bean versus replacing the service with a mock.

**Exercise 7 — MockMvc and HTTP server.** Run the same authorization scenario with MockMvc and with **RANDOM_PORT** plus an HTTP client. Explicitly state the infrastructure layers each testing approach covers.

## 13. Key Takeaways

**@SpringBootTest** loads the application's context; **@AutoConfigureMockMvc** creates MockMvc to dispatch simulated requests through Spring MVC. When **addFilters = true** is kept, requests pass through servlet filters and Spring Security according to the active configuration in the test context.

Use **@WithMockUser** to test authorization with a mocked identity. Send credentials through authentication filters when verifying login, providers, and password encoders. Use **csrf()** for state-changing requests when CSRF is enabled. For JWT or OAuth2, distinguish authentication-mocking post-processors from real decoder or protocol tests.

Choose MockMvc when testing integration inside a Servlet application without opening an HTTP port. When you need to verify the embedded server or network transport, start a real server and use an HTTP client.
