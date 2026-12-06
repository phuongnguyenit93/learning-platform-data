# Testing the enabled, exposed, and secured endpoint matrix

An Actuator endpoint may be unreachable because it is disabled, unexposed, lacking authorization, or failing CSRF checks. These causes belong to different layers. Testing only “URL returns 200” or “URL returns 403” is not enough to prove management policy is correct.

In the **Testing Actuator** chapter, this lesson builds a matrix testing those layers independently and then in combination. Examples use Spring Boot 3.5, Spring Security 6.5, Spring MVC, and JUnit Jupiter. Write requests are tested against a safe fixture endpoint rather than calling shutdown or altering a running application's configuration.

## 1. Three main layers and one request condition

| Layer | Question | Configuration example |
|---|---|---|
| Access/enablement | Are the endpoint and operation permitted? | `management.endpoint.info.access` |
| Exposure | Which HTTP/JMX transport exposes it? | `management.endpoints.web.exposure.include` |
| Security | Does this identity have permission to call it? | `SecurityFilterChain` |
| Request condition | Are method, body, and CSRF valid? | POST with valid token |

In Boot 3.5, access includes `none`, `read-only`, and `unrestricted`. Exposure is a separate choice: a permitted endpoint is not automatically exposed over HTTP.

Actuator `unrestricted` concerns whether the operation is allowed to exist, not a requirement to let anonymous callers access it. Security still decides which identities may invoke it.

Global `max-permitted` can constrain access even when an individual endpoint allows more. `exclude` takes precedence over `include` for exposure. See [Actuator: access and exposure](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

For older Boot lines using `management.endpoint.<id>.enabled`, swap the access axis for the mechanism supported by that version. Do not use a newer Boot property and conclude an older version was tested.

## 2. Write the expected matrix before test code

Suppose an endpoint supports both reads and writes with this HTTP policy:

- `OPS_READ` or `OPS_WRITE` may read.
- Only `OPS_WRITE` may write.
- Writes require valid CSRF in the fixture.
- Anonymous callers may not read.
- Only selected endpoints are exposed.

Minimal matrix:

| Access | HTTP exposure | Request | Identity | CSRF | Expected outcome in fixture |
|---|---|---|---|---|---|
| unrestricted | Yes | GET | OPS_READ | N/A | 200 |
| unrestricted | Yes | GET | Anonymous | N/A | 401 |
| unrestricted | Yes | GET | USER | N/A | 403 |
| unrestricted | Yes | POST | OPS_READ | Valid | 403 |
| unrestricted | Yes | POST | OPS_WRITE | Missing | 403 |
| unrestricted | Yes | POST | OPS_WRITE | Valid | 200 |
| none | In include | GET | OPS_WRITE | N/A | 404 |
| unrestricted | No | GET | OPS_WRITE | N/A | 404 |
| unrestricted | Both include and exclude | GET | OPS_WRITE | N/A | 404 |
| read-only | Yes | GET | OPS_READ | N/A | 200 |
| read-only | Yes | POST | OPS_WRITE | Valid | 405 in this fixture |
| unrestricted yet max-permitted=read-only | Yes | POST | OPS_WRITE | Valid | Write unavailable |

These codes reflect the fixture and security chain of this lesson. Another application might return a login redirect, use a different entry point, or conceal resources with 404. Do not treat the table as universal HTTP status rules across every system.

Specifically, to test that an endpoint is hidden, use an identity permitted by security to pass the URL check. An anonymous request blocked before routing cannot reveal whether the mapping exists.

## 3. Distinguish causes from status codes

| Result | What might have happened |
|---|---|
| 200 | Request handled, yet body and side effects still need checking |
| 401 | Missing valid authentication per entry point |
| 403 | Missing permission, CSRF, or other policy denial |
| 404 | No available mapping, wrong path/port, or concealment policy |
| 405 | Resource/path exists yet HTTP method is unsupported |
| 302 | Login flow or proxy redirect |
| 503 | Health reflects an unhealthy state, not necessarily missing permissions |

Do not write an assertion “anything other than 200 passes” for denial cases. On a mistyped path, such a security test still passes even if the real endpoint is misconfigured wide open.

Every negative case should pair with a positive case on the exact same URL to prove the right resource is being tested.

## 4. Choose the test layer

This lesson uses `@SpringBootTest` with a mock web environment and `@AutoConfigureMockMvc` to load Actuator, exposure settings, and the real security filter chain in the context without opening TCP ports.

Suitable for verifying:

- Operations are discovered.
- Exposure builds the right mappings.
- Security chain admits or denies requests.
- CSRF takes effect.
- Basic JSON responses.

Does not yet prove:

- A separate management listener binds the right port.
- TLS, firewalls, ingress, or environment routing.
- Accounts/tokens are authenticated by the real identity provider.
- Deployment artifacts carry the identical configuration.

When verifying a separate management port, use a live server with `RANDOM_PORT` and `@LocalManagementPort`. MockMvc does not replace listener tests.

`@AutoConfigureMockMvc` adds filters from the application context by default. Do not set `addFilters=false` in a test intended to prove security. See [AutoConfigureMockMvc API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/web/servlet/AutoConfigureMockMvc.html).

## 5. Dependencies

In a project using Boot dependency management:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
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
```

The example is a standalone fixture. When adapting to a real project, avoid duplicate dependencies and do not replace production policy with a fixture and call it real config testing.

## 6. Safe fixture with read and write operations

File `MatrixTestApplication.java` in test sources:

```java
package com.example.operations;

import static org.springframework.security.config.Customizer.withDefaults;

import java.util.Map;
import org.springframework.boot.actuate.endpoint.annotation.Endpoint;
import org.springframework.boot.actuate.endpoint.annotation.ReadOperation;
import org.springframework.boot.actuate.endpoint.annotation.WriteOperation;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
@EnableAutoConfiguration
class MatrixTestApplication {

    @Bean
    OpsDemoEndpoint opsDemoEndpoint() {
        return new OpsDemoEndpoint();
    }

    @Bean
    SecurityFilterChain matrixSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(requests -> requests
                .requestMatchers(HttpMethod.GET, "/actuator/opsdemo")
                    .hasAnyRole("OPS_READ", "OPS_WRITE")
                .requestMatchers(HttpMethod.POST, "/actuator/opsdemo")
                    .hasRole("OPS_WRITE")
                .anyRequest().denyAll());
        http.httpBasic(withDefaults());
        return http.build();
    }

    @Endpoint(id = "opsdemo")
    static class OpsDemoEndpoint {

        @ReadOperation
        public Map<String, Object> read() {
            return Map.of("state", "ready");
        }

        @WriteOperation
        public Map<String, Object> write() {
            return Map.of("accepted", true);
        }
    }
}
```

The write operation only returns an acknowledgment without stopping the app or mutating resources. Its purpose is testing mapping and permissions of a write operation.

The security chain uses fixed paths to make the test clear: an authorized caller still passes security to the URL even when the operation is not discovered, allowing testing of the access/exposure layer behind it.

This is a fixture, not a production-wide security chain template, because `anyRequest().denyAll()` blocks everything else. A real app needs rules for business APIs and other endpoints too.

CSRF stays enabled. There is no need to turn it off to test write operations.

## 7. Testing roles and CSRF when the endpoint is available

File `EndpointSecurityMatrixTest.java`:

```java
package com.example.operations;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(
        classes = MatrixTestApplication.class,
        properties = {
                "management.endpoints.web.base-path=/actuator",
                "management.endpoints.web.exposure.include=opsdemo",
                "management.endpoint.opsdemo.access=unrestricted"
        })
@AutoConfigureMockMvc
class EndpointSecurityMatrixTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotRead() throws Exception {
        mvc.perform(get("/actuator/opsdemo"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void ordinaryUserCannotRead() throws Exception {
        mvc.perform(get("/actuator/opsdemo")
                        .with(user("member").roles("USER")))
                .andExpect(status().isForbidden());
    }

    @Test
    void readerCanRead() throws Exception {
        mvc.perform(get("/actuator/opsdemo")
                        .with(user("reader").roles("OPS_READ")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.state").value("ready"));
    }

    @Test
    void readerCannotWriteEvenWithValidCsrf() throws Exception {
        mvc.perform(post("/actuator/opsdemo")
                        .with(user("reader").roles("OPS_READ"))
                        .with(csrf()))
                .andExpect(status().isForbidden());
    }

    @Test
    void writerCannotWriteWithoutCsrf() throws Exception {
        mvc.perform(post("/actuator/opsdemo")
                        .with(user("writer").roles("OPS_WRITE")))
                .andExpect(status().isForbidden());
    }

    @Test
    void writerCannotWriteWithInvalidCsrf() throws Exception {
        mvc.perform(post("/actuator/opsdemo")
                        .with(user("writer").roles("OPS_WRITE"))
                        .with(csrf().useInvalidToken()))
                .andExpect(status().isForbidden());
    }

    @Test
    void writerCanWriteWithValidCsrf() throws Exception {
        mvc.perform(post("/actuator/opsdemo")
                        .with(user("writer").roles("OPS_WRITE"))
                        .with(csrf()))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.accepted").value(true));
    }
}
```

### Separate roles and CSRF to avoid false passes

The “reader cannot write” case **includes valid CSRF**, so it cannot pass merely because the token is missing. The “writer without CSRF” case uses the right role, so it truly tests the CSRF layer.

If every POST lacked a token, “reader denied” tests would stay green even if authorization accidentally granted readers write access.

`user(...)` creates a mock principal for MockMvc; it does not verify real passwords or JWTs. It checks authorization once an identity is established. See [Spring Security: MockMvc users](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/authentication.html).

`csrf()` supplies a valid token for the test; `useInvalidToken` constructs the corresponding negative case. See [Spring Security: Testing with CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/csrf.html).

## 8. Testing hidden endpoints using an authorized identity

Access/exposure variants require contexts with distinct configurations. Do not mutate `Environment` inside a single test method expecting already-built mappings to change automatically.

You can use a base test class holding only the contract “an authorized caller still cannot find the endpoint,” and create separate configuration subclasses.

File `EndpointAvailabilityMatrixTest.java` can contain these package-private classes:

```java
package com.example.operations;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

abstract class MissingOpsEndpointContract {

    @Autowired
    MockMvc mvc;

    @Test
    void authorizedReaderStillCannotFindEndpoint() throws Exception {
        mvc.perform(get("/actuator/opsdemo")
                        .with(user("writer").roles("OPS_WRITE")))
                .andExpect(status().isNotFound());
    }
}

@SpringBootTest(
        classes = MatrixTestApplication.class,
        properties = {
                "management.endpoints.web.base-path=/actuator",
                "management.endpoint.opsdemo.access=none",
                "management.endpoints.web.exposure.include=opsdemo"
        })
@AutoConfigureMockMvc
class EndpointAccessNoneTest extends MissingOpsEndpointContract {
}

@SpringBootTest(
        classes = MatrixTestApplication.class,
        properties = {
                "management.endpoints.web.base-path=/actuator",
                "management.endpoint.opsdemo.access=unrestricted",
                "management.endpoints.web.exposure.include=health"
        })
@AutoConfigureMockMvc
class EndpointNotExposedTest extends MissingOpsEndpointContract {
}

@SpringBootTest(
        classes = MatrixTestApplication.class,
        properties = {
                "management.endpoints.web.base-path=/actuator",
                "management.endpoint.opsdemo.access=unrestricted",
                "management.endpoints.web.exposure.include=opsdemo",
                "management.endpoints.web.exposure.exclude=opsdemo"
        })
@AutoConfigureMockMvc
class EndpointExcludedTest extends MissingOpsEndpointContract {
}
```

Same HTTP assertion, three different configuration causes. Class names and properties make the evidence unambiguous.

Because the fixture defines the bean directly with `@Bean`, do not use bean presence or absence as a substitute for HTTP availability assertions. How an endpoint bean is created also depends on auto-configuration and bean conditions.

When testing real application endpoints, you can add bean-condition checks if that is a contract to protect. Do not generalize from an unconditionally created custom bean to every auto-configured endpoint.

## 9. Verifying read-only genuinely removes write operations

File `EndpointReadOnlyTest.java`:

```java
package com.example.operations;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(
        classes = MatrixTestApplication.class,
        properties = {
                "management.endpoints.web.base-path=/actuator",
                "management.endpoints.web.exposure.include=opsdemo",
                "management.endpoint.opsdemo.access=read-only"
        })
@AutoConfigureMockMvc
class EndpointReadOnlyTest {

    @Autowired
    MockMvc mvc;

    @Test
    void readOperationRemainsAvailable() throws Exception {
        mvc.perform(get("/actuator/opsdemo")
                        .with(user("reader").roles("OPS_READ")))
                .andExpect(status().isOk());
    }

    @Test
    void writeOperationIsUnavailableForAuthorizedWriter() throws Exception {
        mvc.perform(post("/actuator/opsdemo")
                        .with(user("writer").roles("OPS_WRITE"))
                        .with(csrf()))
                .andExpect(status().isMethodNotAllowed());
    }
}
```

The write case supplies the proper role and CSRF to eliminate two other rejection causes. In this fixture, the same URL has a GET mapping without a POST operation, so 405 is expected.

To verify global access cap precedence, create a separate class keeping both methods while using:

```properties
management.endpoint.opsdemo.access=unrestricted
management.endpoints.access.max-permitted=read-only
management.endpoints.web.exposure.include=opsdemo
```

Do not check only that GET returns 200 and conclude `max-permitted` blocked writes. Send a security-valid POST and verify the write operation is unavailable.

## 10. When real authentication needs testing

Mock principals do not test:

- Real password encoders and accounts.
- Expired tokens.
- JWT signatures, issuers, or audiences.
- Claim-to-authority conversion.
- mTLS or gateway authentication mechanisms.

Keep MockMvc role tests for fast policy checks, then add just enough cases for the system's real authentication. For example, test valid/invalid credentials with an HTTP client against a live test server, or test resource servers using appropriate test support.

A 401 from an invalid token does not replace the 403 test of a valid identity lacking authorization.

If the system uses OAuth2 scopes, test authorities matching real policy. `roles("OPS_READ")` creates authority `ROLE_OPS_READ`; it is not equivalent to any arbitrary authority containing `OPS_READ`.

## 11. Response content is also an axis

“Permission to call” and “which details can be viewed” can differ. For health or config endpoints, verify the body per identity:

| Case | What to check |
|---|---|
| Public health | Permitted status only, no sensitive details |
| Authorized health reader | Details matching policy and schema |
| Info | Only permitted metadata published |
| Env/configprops | Sanitization and `show-values` matching config |
| Write endpoint | Expected result and side effects, not status alone |

Do not use `status=200` as proof of sanitization.

When a real operation mutates state, check that denied requests cause no mutation and valid requests affect only the right target. This lesson's stateless fixture does not replace testing side effects of loggers, caches, or mutating custom endpoints.

## 12. Covering the right channels and ports

Web exposure and JMX exposure are separate choices. Not exposing over HTTP does not prove the endpoint is also absent from JMX.

If JMX is in deployment scope, add cases for that channel and its access mechanism. Do not run an HTTP matrix and claim every management channel was tested.

Similarly, a separate management port introduces another axis:

- The right endpoint is reachable on the management port.
- It is not accidentally exposed on the business port if policy forbids it.
- Identities and TLS are right on the management path.
- Additional health probes on the business port, if configured, are tested separately.

Use a live server and `@LocalManagementPort` for port-separation evidence. The MockMvc tests here focus on a single mock web context sharing paths.

## 13. Using near-production config while staying controlled

A useful suite typically includes:

1. Small fixtures demonstrating mechanisms and guarding specific rules.
2. Tests using the application's real configuration.
3. Deployment verification for ports, TLS, proxies, and network policies.

When testing the real application:

- Specify active profiles and properties explicitly.
- Do not open `include=*` in tests if the goal is verifying production exposure.
- Do not swap the real security chain for `permitAll`.
- Do not use `addFilters=false`.
- Do not mock contributors in ways that break auto-configuration conditions under test.
- Keep external dependencies controlled so network errors do not mask test goals.

Spring Boot builds contexts from `@SpringBootTest` config and caches contexts. Distinct property sets produce distinct contexts; you do not need to restart for every role combination when mappings are unchanged. See [Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html).

## 14. Shrinking test count while keeping evidence

You do not need the Cartesian product of every access mode, endpoint, role, and body. Pick cases separating causes:

- One positive case per operation.
- One negative case per permission boundary.
- One `access=none` case.
- One unexposed case.
- One `exclude` overriding `include` case.
- One `read-only` case.
- One `max-permitted` case if the app uses the cap.
- Missing/invalid CSRF cases when policy uses CSRF.
- Published payload cases per identity.

Special endpoints like `shutdown`, `heapdump`, or `startup` drain carry their own consequences and may need isolated tests in suitable environments. Do not send impactful requests against a shared app just to check a box in a generic matrix.

Naming tests after the violated policy is clearer than a giant parameterized test reporting only “case 17 failed” without explaining which axis broke.

## 15. Ways to create false passes

| Practice | Why it is insufficient |
|---|---|
| Testing only anonymous gets 401 | Security can reject non-existent routes too |
| Testing only admin gets 200 | Fails to protect permissions for other users |
| Every POST lacks CSRF | Fails to test real authorization |
| Setting `addFilters=false` | Removes the very layer under test |
| Expecting any 4xx | Masks wrong paths or misconfiguration |
| Including all endpoints in tests | Fails to test real exposure |
| Standalone MockMvc with only a controller | Skips Actuator discovery/auto-configuration |
| Mutating properties after context refresh | Does not rebuild mappings as expected |
| Checking only that bean is in context | Does not prove endpoint is exposed |
| Checking status only | Can miss leaked details or wrong side effects |
| Using MockUser and concluding JWT is valid | Does not test real authentication |

When a test fails, identify which layer handled the request before changing assertions.

## 16. Running the suite and diagnosing

In a project containing the fixture, run via Maven wrapper on Windows:

```powershell
.\mvnw.cmd "-Dtest=EndpointSecurityMatrixTest,EndpointAccessNoneTest,EndpointNotExposedTest,EndpointExcludedTest,EndpointReadOnlyTest" test
```

This is a guide to running the example code, not a claim that this lesson executed the suite.

On failure:

1. Check the test class and properties for that case.
2. Verify URL/method matches the positive case.
3. Check the principal and authorities created.
4. Confirm filters are active in MockMvc.
5. Inspect CSRF separately from roles.
6. Check mappings and available operations.
7. Read body/Content-Type in case of redirects or unexpected responses.
8. Avoid printing real credentials or tokens in diagnostic output.

Do not fix failures by opening all permissions so positive tests pass. Negative cases must keep protecting defined boundaries.

## 17. Hands-on exercise

1. Create the fixture and run the role/CSRF matrix.
2. Change the POST rule so `OPS_READ` can write and verify the test catches the mistake.
3. Disable filters in a one-off run, observe which security assertions break, then restore.
4. Set access to `none` while keeping `include`, and test with an authorized principal.
5. Remove the endpoint from `include`.
6. Put the endpoint in both `include` and `exclude`.
7. Test `read-only` and global `max-permitted`.
8. Pick a real endpoint in your project and write a matching matrix for its policy.
9. List remaining evidence gaps for JMX, management port, authentication, and deployment environment.

Be able to explain:

- Why does enabled/access differ from exposure?
- Why does 401 not prove an endpoint does not exist?
- Why do POST role tests need valid CSRF?
- Why does `unrestricted` not mean `permitAll`?
- Why does bean existence not prove HTTP mapping exists?
- Why must negative cases share the exact URL of a positive case?
- Why does `MockUser` not test the identity provider?
- Why does the same security status not always have the same cause?

A solid matrix clarifies both which endpoints are permitted to serve and which identities are permitted to use them. Separating layers and controlling request conditions helps Spring Boot Actuator tests catch misconfigurations rather than merely producing a set of “non-200” responses.