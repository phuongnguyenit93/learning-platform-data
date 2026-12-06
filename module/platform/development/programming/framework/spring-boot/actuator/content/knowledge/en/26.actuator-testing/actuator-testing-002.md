# Testing health group payloads, HTTP status codes, and visibility

A proper health group must answer three independent questions: which contributors are aggregated, how that status maps to HTTP, and how much detail the caller is allowed to see. Testing only that an endpoint returns `200` misses many critical configuration bugs.

This lesson builds a `payments` group with controllable inputs. Tests run through real Actuator and Spring Security inside a test context to verify JSON payloads, `UP`/`DOWN` mappings, access control, and detail visibility.

Code examples target Spring Boot 3.4.x, Spring MVC, Spring Security, and JUnit 5. Use your project's dependency management; when moving to another framework generation, verify package imports and test mechanisms accordingly.

## 1. Define the group contract before writing tests

Suppose the system requires this contract:

- `/actuator/health/payments` aggregates only the `paymentGateway` contributor.
- Unauthenticated callers are rejected with HTTP `401` per the example's HTTP Basic policy.
- Callers with role `HEALTH_READER` can see overall status, without components/details.
- Callers with role `OPS` can see components and allowed diagnostic details.
- Component subpaths under the group are restricted to `OPS`.
- When gateway is `UP`, the group returns `UP` with HTTP `200`.
- When gateway is `DOWN`, the group returns `DOWN` with HTTP `503` per default mapping.
- Contributors outside the group do not alter the group's status.

This is a sample policy, not a universal default. A public health endpoint for a load balancer may need a different access contract.

The key distinction is between **permission to send requests to the endpoint** and **permission to view health details**. Spring Security controls HTTP access; health properties control information visibility. Setting `roles` on health alone does not create a rule denying URL access. [Health information and health groups](https://docs.spring.io/spring-boot/3.4/reference/actuator/endpoints.html)

## 2. Build a test matrix

| Caller | Gateway status | Expected HTTP | Payload to confirm |
|---|---|---:|---|
| Anonymous | `UP` | 401 | Does not leak group's private health content |
| Authenticated, wrong role | `UP` | 403 | Does not bypass URL policy |
| `HEALTH_READER` | `UP` | 200 | `status=UP`, no components/details |
| `OPS` | `UP` | 200 | Expected component present with safe details |
| `HEALTH_READER` | `DOWN` | 503 | `status=DOWN`, still no details leaked |
| `OPS` | `DOWN` | 503 | Component `DOWN` with appropriate reason code |
| `OPS`, external contributor fails | Gateway `UP` | 200 | Group remains `UP`, no out-of-scope contributors |
| `HEALTH_READER`, calling subpath | `UP` | 403 | Cannot use component path to bypass permissions |

The matrix prevents testing only the happy path with an admin account. Both failure states and denied callers must be tested, because that is where diagnostic information tends to leak unexpectedly.

## 3. Choose the right test level

| Level | Verifies well | Does not fully prove |
|---|---|---|
| `HealthIndicator` unit test | Logic turning dependency results into `Health` | Group membership, HTTP mapping, security filters |
| Actuator integration via MockMvc | Endpoint, group, JSON, mapping, authorization in Servlet test context | Separate management port, TLS, proxies, out-of-process networking |
| HTTP test on random port | Real web server, paths, and HTTP processing chain | External network/load balancer policies outside test env |
| Deployed environment smoke test | Real URL, gateway, probe credentials | All internal logic branches unless sufficient scenarios are triggered |

The primary example uses `@SpringBootTest` with `@AutoConfigureMockMvc` to load Actuator auto-configuration and retain security filters. A controller-focused `@WebMvcTest` typically lacks the management components needed for testing.

Do not build a fake controller returning health-like JSON and call it an Actuator integration test. Nor should you disable filters with `addFilters=false` when authorization is part of the target.

## 4. Health group configuration for the example

The content policy can be expressed in YAML as:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health"
  endpoint:
    health:
      show-details: never
      show-components: never
      group:
        payments:
          include: paymentGateway
          show-details: when-authorized
          show-components: when-authorized
          roles: OPS
```

Global settings hide details; the `payments` group overrides visibility for its specific role. `roles: OPS` here specifies who is allowed to view health detail contents, not the sole list of callers permitted to access the group URL.

`paymentGateway` must match a registered contributor name. By default Spring Boot validates group membership on startup, so a misspelled name can prevent the test context from starting. Do not disable this validation just to let a typo slide. [Health group configuration and validation](https://docs.spring.io/spring-boot/3.4/reference/actuator/endpoints.html)

In the self-contained test below, properties are declared directly on the annotation so readers see the exact active policy without relying on an unshown external profile.

## 5. Prepare test dependencies

Example with Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-web'
implementation 'org.springframework.boot:spring-boot-starter-actuator'
implementation 'org.springframework.boot:spring-boot-starter-security'

testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'org.springframework.security:spring-security-test'
```

`spring-security-test` provides ways to attach principals/roles to test requests and generate HTTP Basic headers. Mock principals suit testing authorization; an additional HTTP Basic test verifies a real authentication path in the sample context. [Testing authorization with MockMvc](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)

## 6. Self-contained test example

Place the following class in the sample project's test source set. The test uses a minimal application configuration without component-scanning all business services or calling a real payment gateway.

```java
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthEndpoint;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.boot.actuate.health.Status;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(
        classes = HealthGroupHttpTest.TestApplication.class,
        properties = {
                "management.endpoints.web.exposure.include=health",
                "management.health.defaults.enabled=false",
                "management.endpoint.health.show-details=never",
                "management.endpoint.health.show-components=never",
                "management.endpoint.health.group.payments.include=paymentGateway",
                "management.endpoint.health.group.payments.show-details=when-authorized",
                "management.endpoint.health.group.payments.show-components=when-authorized",
                "management.endpoint.health.group.payments.roles=OPS"
        })
@AutoConfigureMockMvc
@Execution(ExecutionMode.SAME_THREAD)
class HealthGroupHttpTest {
    private static final String GROUP = "/actuator/health/payments";

    @Autowired
    MockMvc mvc;

    @Autowired
    @Qualifier("paymentGateway")
    ControlledHealthIndicator gateway;

    @Autowired
    @Qualifier("unrelated")
    ControlledHealthIndicator unrelated;

    @BeforeEach
    void resetIndicators() {
        gateway.setStatus(Status.UP);
        unrelated.setStatus(Status.UP);
    }

    @Test
    void anonymousCannotReadPrivateGroup() throws Exception {
        mvc.perform(get(GROUP).accept(MediaType.APPLICATION_JSON))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.components").doesNotExist());
    }

    @Test
    void unrelatedRoleIsForbidden() throws Exception {
        mvc.perform(get(GROUP)
                        .with(user("ordinary-user").roles("USER")))
                .andExpect(status().isForbidden());
    }

    @Test
    void readerSeesOnlyUpStatus() throws Exception {
        mvc.perform(get(GROUP)
                        .with(user("reader").roles("HEALTH_READER")))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.components").doesNotExist())
                .andExpect(jsonPath("$.details").doesNotExist());
    }

    @Test
    void opsSeesSelectedContributorAndSafeDetails() throws Exception {
        mvc.perform(get(GROUP).with(user("operator").roles("OPS")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.components.paymentGateway.status").value("UP"))
                .andExpect(jsonPath("$.components.paymentGateway.details.reasonCode")
                        .value("OK"))
                .andExpect(jsonPath("$.components.unrelated").doesNotExist());
    }

    @Test
    void downMapsTo503AndKeepsDetailsForOps() throws Exception {
        gateway.setStatus(Status.DOWN);

        mvc.perform(get(GROUP).with(user("operator").roles("OPS")))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.status").value("DOWN"))
                .andExpect(jsonPath("$.components.paymentGateway.status").value("DOWN"))
                .andExpect(jsonPath("$.components.paymentGateway.details.reasonCode")
                        .value("GATEWAY_UNAVAILABLE"));
    }

    @Test
    void downDoesNotRevealDetailsToReader() throws Exception {
        gateway.setStatus(Status.DOWN);

        mvc.perform(get(GROUP)
                        .with(user("reader").roles("HEALTH_READER")))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.status").value("DOWN"))
                .andExpect(jsonPath("$.components").doesNotExist())
                .andExpect(jsonPath("$.details").doesNotExist());
    }

    @Test
    void unrelatedFailureDoesNotChangeGroup() throws Exception {
        unrelated.setStatus(Status.DOWN);

        mvc.perform(get(GROUP).with(user("operator").roles("OPS")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.components.paymentGateway.status").value("UP"))
                .andExpect(jsonPath("$.components.unrelated").doesNotExist());

        mvc.perform(get("/actuator/health"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.status").value("DOWN"));
    }

    @Test
    void readerCannotBypassPolicyWithComponentPath() throws Exception {
        mvc.perform(get(GROUP + "/paymentGateway")
                        .with(user("reader").roles("HEALTH_READER")))
                .andExpect(status().isForbidden());
    }

    @Test
    void opsCanReadComponentPath() throws Exception {
        mvc.perform(get(GROUP + "/paymentGateway")
                        .with(user("operator").roles("OPS")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.details.reasonCode").value("OK"));
    }

    @Test
    void basicAuthenticationUsesConfiguredTestUser() throws Exception {
        mvc.perform(get(GROUP).with(httpBasic("ops", "test-only")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.components.paymentGateway.status").value("UP"));

        mvc.perform(get(GROUP).with(httpBasic("ops", "wrong-password")))
                .andExpect(status().isUnauthorized());
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import({Fixtures.class, TestSecurity.class})
    static class TestApplication {
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class Fixtures {
        @Bean("paymentGateway")
        ControlledHealthIndicator paymentGateway() {
            return new ControlledHealthIndicator();
        }

        @Bean("unrelated")
        ControlledHealthIndicator unrelated() {
            return new ControlledHealthIndicator();
        }
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestSecurity {
        @Bean
        SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
            http.authorizeHttpRequests(authorize -> authorize
                    .requestMatchers("/actuator/health/payments")
                        .hasAnyRole("HEALTH_READER", "OPS")
                    .requestMatchers("/actuator/health/payments/**")
                        .hasRole("OPS")
                    .requestMatchers(EndpointRequest.to(HealthEndpoint.class))
                        .permitAll()
                    .anyRequest().denyAll());
            http.httpBasic(Customizer.withDefaults());
            return http.build();
        }

        @Bean
        UserDetailsService testUsers() {
            return new InMemoryUserDetailsManager(
                    User.withUsername("ops")
                            .password("{noop}test-only")
                            .roles("OPS")
                            .build());
        }
    }

    static class ControlledHealthIndicator implements HealthIndicator {
        private final AtomicReference<Status> current =
                new AtomicReference<>(Status.UP);

        void setStatus(Status status) {
            current.set(status);
        }

        @Override
        public Health health() {
            Status status = current.get();
            return Health.status(status)
                    .withDetail("reasonCode", Status.UP.equals(status)
                            ? "OK" : "GATEWAY_UNAVAILABLE")
                    .build();
        }
    }
}
```

Credentials and `{noop}` appear only in this illustrative test setup, not as a production password storage pattern. Mock users via `.with(user(...))` do not need to exist in `UserDetailsService`; they test authorization after a principal is established.

Since the tests use only GET, there is no need to disable CSRF. Habitually disabling all security or CSRF causes test setup to diverge from what needs verification.

## 7. Why were the fixtures designed this way?

### 7.1. Calling no external dependencies

`ControlledHealthIndicator` lets you explicitly set `UP` or `DOWN` without relying on DNS, networking, or a real gateway. Failure tests therefore do not wait on arbitrary timeouts or impact external systems.

This is an endpoint/group/security integration test; real gateway checking logic needs a separate test suite with stubs or an appropriate integration environment.

### 7.2. Including an out-of-group contributor as a control

If only one contributor existed in the entire context, an overly broad group config might still produce the same response. The `unrelated` fixture proves the group genuinely excludes it.

The test also confirms global health becomes `DOWN` while the group stays `UP`. Differing statuses are intentional membership behavior, not a contradiction.

### 7.3. Resetting between tests

Spring may reuse the test context. Mutable state from a previous test does not reset to `UP` merely because JUnit instantiates a new test class instance.

`@BeforeEach` resets both fixtures; `SAME_THREAD` prevents methods in this class from running concurrently. If you organize tests sharing similar fixtures across multiple classes or enable parallel execution more broadly, isolate further per suite design.

Do not use `Thread.sleep` hoping a fixture changed state. Here updates and reads are synchronous, so no wait is needed.

## 8. Semantic content assertions

Key assertions in the example:

- `$.status`: overall status of the exact group.
- `$.components.paymentGateway.status`: selected contributor is actually present.
- `$.components.unrelated`: out-of-scope contributor does not appear.
- `reasonCode`: safe detail matching the scenario.
- Absence of `components`/`details` for restricted readers.

Do not snapshot the entire raw JSON just to verify a small contract. Field ordering, metadata, or out-of-contract components can change without breaking protected behavior.

`contentTypeCompatibleWith` is preferable to forcing an exact invariant charset/version string. If the application has a strict media type contract, test it in a dedicated test.

Do not check for stack traces, internal hostnames, or URLs with credentials as “required details.” Design details with error codes and necessary context first, then test those exposure boundaries.

## 9. Testing HTTP mapping independently of JSON status

A body `{"status":"DOWN"}` paired with HTTP `200` can mislead probes or load balancers. Conversely, HTTP `503` does not prove the body contains the desired group and contributor; it could also come from a proxy or another handler error.

Therefore, the `DOWN` test must assert both `isServiceUnavailable()` and `$.status=DOWN`. Similarly, the `UP` test checks both code and body.

If the application has custom mappings, set expectations per that policy. For example, a `FATAL` status needs:

- Severity ordering so the aggregator selects the right overall status.
- Explicitly configured HTTP mapping.
- Tests combining it with other statuses.
- Tests verifying key mappings like `DOWN`/`OUT_OF_SERVICE` remain intact when adding custom mappings.

Custom mappings can affect defaults. Do not test only the new status while neglecting statuses already used by probes. [Health endpoint status mapping](https://docs.spring.io/spring-boot/3.4/reference/actuator/endpoints.html)

## 10. Properly understanding 401, 403, and 404 in tests

Under the example's HTTP Basic policy:

| HTTP code | Meaning to verify |
|---|---|
| 401 | Unauthenticated or invalid credentials |
| 403 | Authenticated but lacks permission under URL rules |
| 404 | Resource/path not exposed or not represented per endpoint policy |
| 503 | Group accessed and mapped to an unavailable status |

Applications using form login, OAuth2, or a custom entry point may return redirects or different behavior for anonymous requests. Do not assume every Spring Security setup returns `401` like this example.

An overly broad `is4xxClientError()` assertion can hide mistakes: a group meant to return `403` actually returning `404` because it was never registered. Assert specific codes whenever the code is part of the contract.

Matcher order also needs protection. If a `permitAll` rule for all health paths is placed ahead of a group's specific rule, it can match first and erase the private policy. Spring Security applies the first matching rule in the authorization chain. [Authorization rule ordering](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)

## 11. Sample tests vs. production config tests serve different roles

The sample class uses a minimal application context to illustrate all behavioral layers cleanly. It does not prove a separate repository's `SecurityFilterChain` or production profile is correct.

When applying to a real project:

1. Keep the security and group configuration the application actually uses in key integration tests.
2. Replace unstable dependencies with fixtures at appropriate boundaries.
3. Avoid overriding the exact properties you intend to verify.
4. Have deployment-profile tests if membership or access policies vary across environments.
5. Verify path aliases, base paths, and component subpaths the application actually exposes.

For instance, if a test adds role `OPS` to a group while production forgot to declare it, the test passes while production lets a broader group of authenticated users view details. That is why self-contained examples must be distinguished from tests guarding real application config.

## 12. Adding smoke tests for a separate management port

MockMvc does not open a TCP connection to a separate management port. If production separates the management port, add an HTTP test using random ports to verify real server routing.

Structure in Spring Boot 3.x:

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = "management.server.port=0")
class ManagementPortSmokeTest {
    @LocalManagementPort
    int managementPort;

    // Send HTTP to managementPort with the project's test client,
    // using the right credentials/roles and asserting codes and needed JSON.
}
```

`@LocalManagementPort` in this snippet comes from `org.springframework.boot.test.web.server`. This is an additional smoke test skeleton; complete it with the project's application/test fixtures and client.

Do not let a client automatically point at the application port and conclude a separate management endpoint is missing. When testing random ports, read the exact runtime-allocated port.

Socket-based smoke tests still do not test network policy, reverse proxies, or external TLS termination. Those layers need verification in the appropriate integration environment.

## 13. Issues that make tests flaky

| Issue | Symptom | How to handle |
|---|---|---|
| Auto-configured indicator depends on environment | Context fluctuates between UP and DOWN | Isolate fixtures or use a controlled dependency env |
| Response cached with TTL | Fixture changes yet reads stale state | Check TTL; disable cache in logic tests or test cache separately |
| Shared context retains state | Passes alone, fails in suite | Reset state and avoid parallelism on shared fixtures |
| Wrong contributor name | Context fails to start or group lacks data | Fix ID to match actual registration; keep validation on |
| Security filters disabled | Anonymous tests pass unexpectedly | Keep filters and test with proper principals |
| Overly broad URL rule placed first | Private group becomes public | Test negative paths and check matcher order |
| Asserting full raw JSON | Breaks on unrelated changes | Assert fields belonging to the contract |
| Not testing DOWN | Mapping or detail leaks missed | Cover failure branches for both reader and OPS |
| Calling real dependency to force errors | Long timeouts, external side effects | Use fixtures/stubs at the appropriate test boundary |

If the goal is testing caching behavior itself, write a dedicated test with a controlled clock or bounded waits and clear criteria. Do not sprinkle `sleep` into every health test to work around an unexamined TTL.

## 14. Hands-on exercise

Starting from the `payments` matrix:

1. Run the tests with initial fixtures and check off each matrix row.
2. Replace `include` with a bogus name in lab config, observe the validation failure, and restore it.
3. Move `permitAll` ahead of the private rule, confirm the anonymous test catches the misconfiguration, and restore it.
4. Change `show-details` to `always` in the lab and check whether the reader test catches the info leak.
5. Customize the `DOWN` mapping in a separate config test and show that HTTP assertions detect the deviation from the original contract.
6. Add a new health contributor outside the group and verify the group does not accidentally depend on it.
7. Add a smoke test if the real application uses a separate management port or base path.

Deliberate misconfigurations belong strictly to test environments. The goal is proving tests catch meaningful faults rather than merely passing green when config happens to be right.

## 15. Completion criteria

The test suite meets its goal when:

- Group membership is verified with both in-scope and out-of-scope contributors.
- Both JSON status and HTTP status are confirmed for healthy and failing states.
- Anonymous, wrong role, reader, and operator each have clear distinct expectations.
- URL access control is tested separately from components/details visibility.
- Subpaths do not become a way to bypass group policy.
- Fixtures are stable, free of external service dependencies, and leak no state between tests.
- Real application configuration has corresponding integration tests alongside illustrative examples.
- Aspects MockMvc cannot cover have smoke tests at the appropriate layer.

A health group is both an operational and a security contract. Testing payloads, status codes, and permissions thoroughly keeps probes accurate while confining diagnostic details to those authorized to use them.