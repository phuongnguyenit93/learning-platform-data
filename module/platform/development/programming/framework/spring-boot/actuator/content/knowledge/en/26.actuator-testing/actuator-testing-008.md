# Asserting sensitive values are sanitized by role

An Actuator endpoint can be protected by authentication and still return too much data to a signed-in account. Conversely, seeing `******` in one response does not prove every role and every read path sanitizes properly.

Tests must verify two policy layers: who may access the endpoint, and which values an authorized caller is permitted to see. This lesson uses recognizable canary values to test `/actuator/env` and `/actuator/configprops`, including the case where an operator may view ordinary configuration while designated secrets stay masked.

Examples use Spring Boot 3.5.x, Spring MVC, Spring Security, and JUnit 5. Canary values are purely test data, not real credentials or tokens.

## 1. Distinguish three protection layers

| Layer | Question | Common mechanism |
|---|---|---|
| Endpoint exposure | Does the endpoint exist on the management path? | Exposure, endpoint access, management port, and network |
| Access control | Is the caller allowed to send requests to the endpoint? | Spring Security and authentication/authorization |
| Value visibility | Within a valid response, which values are shown or masked? | `show-values`, endpoint roles, `SanitizingFunction` |

Endpoint `roles` govern value visibility within the corresponding mechanism. They do not replace a Spring Security rule protecting the URL. Test unauthenticated callers, callers with the wrong role, and callers allowed access yet not cleared to view raw values separately.

In Spring Boot 3.5, values on sanitization-aware endpoints such as `env`, `configprops`, and `quartz` are masked by default policy. `show-values` can be `never`, `always`, or `when-authorized`; an active `SanitizingFunction` can still mask data even when the caller is cleared to see raw values. [Sanitize sensitive values](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)

Do not extrapolate this policy into a guarantee that custom endpoints, logs, heap dumps, or health details are automatically scrubbed the same way.

## 2. Write a per-role visibility contract

Suppose an organization defines two operational roles:

- `AUDITOR`: allowed to read configuration structure, yet all values on the target endpoints must stay masked.
- `CONFIG_ADMIN`: allowed to see ordinary configuration values for diagnostics, yet identified secret fields always remain masked.

Sample matrix:

| Caller | URL access? | Ordinary value | `client-secret` |
|---|---|---|---|
| Anonymous | No, HTTP 401 per sample HTTP Basic | No valid config response | Not leaked |
| Role `USER` | No, HTTP 403 | No valid config response | Not leaked |
| `AUDITOR` | Yes | Masked | Masked |
| `CONFIG_ADMIN` | Yes | Visible | Masked by fixed rule |

Another policy might choose `never` for every role. In that case, do not open ordinary values for admins merely because the sample does. Derive the matrix from your application's operational needs.

Do not equate “admin” with permission to read all secrets. Diagnostic configuration roles and raw credential retrieval permissions may belong to separate governance mechanisms.

## 3. Create canary data to test without exposing real data

Two synthetic properties:

```properties
lab.observability.public-note=LAB_PUBLIC_CANARY_42
lab.observability.client-secret=LAB_SECRET_CANARY_42
```

Canaries need distinct, easily detectable strings with zero utility outside tests. Tests must confirm these two values actually exist in the environment/binding; otherwise a “secret not found” assertion could pass simply because the fixture never loaded.

Never use secrets from developer machines, CI, or production to test masking. Never check in snapshots of real endpoints containing sensitive data as public fixtures.

Include all three:

- An ordinary value proving the “allowed to view” branch works.
- A sensitive value that stays masked even when that branch is enabled.
- A full-response scan catching copies outside expected JSON paths.

Checking only a property already set to `******` cannot distinguish masking from input data that literally consisted of asterisks.

## 4. Configure visibility per endpoint

Policy example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,env,configprops"
  endpoint:
    env:
      show-values: when-authorized
      roles: CONFIG_ADMIN
    configprops:
      show-values: when-authorized
      roles: CONFIG_ADMIN
```

Both endpoints need independent configuration. Setting `env.roles` does not automatically configure `configprops.roles`.

Under HTTP behavior for these endpoints, omitting explicit `roles` can let `when-authorized` reveal values to any authenticated user. Therefore test an authenticated caller whose role is not granted viewing rights. [show-values and roles rules](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)

Exposure in the example makes sense only when an environment genuinely needs those endpoints. If unneeded, narrowing exposure is better design than exposing and relying solely on masking.

## 5. Masking a secret group even for admins

Example narrow rule for `client-secret` properties:

```java
import java.util.Locale;
import org.springframework.boot.actuate.endpoint.SanitizingFunction;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class DiagnosticRedactionConfiguration {
    @Bean
    SanitizingFunction redactClientSecret() {
        return data -> {
            String normalizedKey = data.getKey()
                    .replace("-", "")
                    .replace("_", "")
                    .replace(".", "")
                    .toLowerCase(Locale.ROOT);

            if (normalizedKey.endsWith("clientsecret")) {
                return data.withSanitizedValue();
            }
            return data;
        };
    }
}
```

`withSanitizedValue()` produces data with a masked value. The API also exposes key, value, and property source for richer rules. [SanitizableData API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/endpoint/SanitizableData.html)

Normalization in this snippet handles `client-secret`, `client_secret`, or `clientSecret` across different export contexts. This is an illustrative rule scope, not a universal secret detector.

If the system has secrets under arbitrary names, nested maps, URLs containing credentials, or dedicated property sources, policy must cover them. Do not match a single keyword and assume everything else is safe.

Sanitizer functions should be lightweight and never log raw values. The redaction layer itself must not introduce a debug data-leak channel.

## 6. Self-contained integration test example

Required dependencies include Actuator, Spring Web, Spring Security, `spring-boot-starter-test`, and `spring-security-test` at project-managed versions.

The test below uses a minimal application context. It preserves Actuator endpoints and a real filter chain, uses mock principals to check roles, and loads only canary data.

```java
import java.util.List;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(
        classes = SensitiveValuesHttpTest.TestApplication.class,
        properties = {
                "management.endpoints.web.exposure.include=env,configprops",
                "management.endpoint.env.show-values=when-authorized",
                "management.endpoint.env.roles=CONFIG_ADMIN",
                "management.endpoint.configprops.show-values=when-authorized",
                "management.endpoint.configprops.roles=CONFIG_ADMIN",
                "lab.observability.public-note=LAB_PUBLIC_CANARY_42",
                "lab.observability.client-secret=LAB_SECRET_CANARY_42"
        })
@AutoConfigureMockMvc
class SensitiveValuesHttpTest {
    private static final String PUBLIC_VALUE = "LAB_PUBLIC_CANARY_42";
    private static final String SECRET_VALUE = "LAB_SECRET_CANARY_42";
    private static final String MASK = "******";

    @Autowired
    MockMvc mvc;

    @Autowired
    ObjectMapper objectMapper;

    @Autowired
    LabProperties properties;

    @Test
    void canariesAreActuallyBound() {
        assertThat(properties.getPublicNote()).isEqualTo(PUBLIC_VALUE);
        assertThat(SECRET_VALUE.equals(properties.getClientSecret()))
                .as("secret fixture must be present before checking redaction")
                .isTrue();
    }

    @Test
    void anonymousAndWrongRoleCannotReadEndpoints() throws Exception {
        for (String path : List.of("/actuator/env", "/actuator/configprops")) {
            MvcResult anonymous = mvc.perform(get(path))
                    .andExpect(status().isUnauthorized())
                    .andReturn();
            assertNoSecret(anonymous);

            MvcResult ordinary = mvc.perform(get(path)
                            .with(user("ordinary").roles("USER")))
                    .andExpect(status().isForbidden())
                    .andReturn();
            assertNoSecret(ordinary);
        }
    }

    @Test
    void auditorCannotSeeOrdinaryValueInEnv() throws Exception {
        mvc.perform(get("/actuator/env/lab.observability.public-note")
                        .with(user("auditor").roles("AUDITOR")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.property.value").value(MASK));
    }

    @Test
    void adminCanSeeOrdinaryValueInEnv() throws Exception {
        mvc.perform(get("/actuator/env/lab.observability.public-note")
                        .with(user("admin").roles("CONFIG_ADMIN")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.property.value").value(PUBLIC_VALUE));
    }

    @ParameterizedTest
    @ValueSource(strings = {"AUDITOR", "CONFIG_ADMIN"})
    void secretRemainsMaskedOnTargetedEnvPath(String role) throws Exception {
        MvcResult result = mvc.perform(
                        get("/actuator/env/lab.observability.client-secret")
                                .with(user("role-test").roles(role)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.property.value").value(MASK))
                .andReturn();
        assertNoSecret(result);
    }

    @ParameterizedTest
    @ValueSource(strings = {"AUDITOR", "CONFIG_ADMIN"})
    void wholeEnvResponseHasNoRawSecret(String role) throws Exception {
        MvcResult result = mvc.perform(get("/actuator/env")
                        .with(user("role-test").roles(role)))
                .andExpect(status().isOk())
                .andReturn();
        assertNoSecret(result);
    }

    @ParameterizedTest
    @ValueSource(strings = {"AUDITOR", "CONFIG_ADMIN"})
    void configpropsRespectsRoleAndPermanentRedaction(String role)
            throws Exception {
        MvcResult result = mvc.perform(get("/actuator/configprops")
                        .with(user("role-test").roles(role)))
                .andExpect(status().isOk())
                .andReturn();

        assertNoSecret(result);
        JsonNode root = objectMapper.readTree(
                result.getResponse().getContentAsString());
        JsonNode values = findLabProperties(root);

        String expectedPublic = "CONFIG_ADMIN".equals(role)
                ? PUBLIC_VALUE : MASK;
        assertThat(values.path("publicNote").asText()).isEqualTo(expectedPublic);
        assertThat(MASK.equals(values.path("clientSecret").asText()))
                .as("configprops clientSecret must remain masked")
                .isTrue();
    }

    @Test
    void adminResponseDoesNotBecomeAuditorResponse() throws Exception {
        String path = "/actuator/env/lab.observability.public-note";

        mvc.perform(get(path).with(user("admin").roles("CONFIG_ADMIN")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.property.value").value(PUBLIC_VALUE));

        mvc.perform(get(path).with(user("auditor").roles("AUDITOR")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.property.value").value(MASK));
    }

    private void assertNoSecret(MvcResult result) throws Exception {
        boolean leaked = result.getResponse().getContentAsString()
                .contains(SECRET_VALUE);
        assertThat(leaked)
                .as("raw secret canary must not appear in response")
                .isFalse();
    }

    private JsonNode findLabProperties(JsonNode root) {
        for (JsonNode context : root.path("contexts")) {
            for (JsonNode bean : context.path("beans")) {
                if ("lab.observability".equals(bean.path("prefix").asText())) {
                    return bean.path("properties");
                }
            }
        }
        throw new AssertionError("lab.observability bean is absent from configprops");
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @EnableConfigurationProperties(LabProperties.class)
    @Import({DiagnosticRedactionConfiguration.class, TestSecurity.class})
    static class TestApplication {
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestSecurity {
        @Bean
        SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
            http.authorizeHttpRequests(authorize -> authorize
                    .requestMatchers(EndpointRequest.to("env", "configprops"))
                        .hasAnyRole("AUDITOR", "CONFIG_ADMIN")
                    .anyRequest().denyAll());
            http.httpBasic(Customizer.withDefaults());
            return http.build();
        }
    }

    @ConfigurationProperties(prefix = "lab.observability")
    public static class LabProperties {
        private String publicNote;
        private String clientSecret;

        public String getPublicNote() {
            return publicNote;
        }

        public void setPublicNote(String publicNote) {
            this.publicNote = publicNote;
        }

        public String getClientSecret() {
            return clientSecret;
        }

        public void setClientSecret(String clientSecret) {
            this.clientSecret = clientSecret;
        }
    }
}
```

`DiagnosticRedactionConfiguration` is the class from the previous section, imported into the sample context. Roles in `.roles(...)` are converted to authorities by Spring Security test conventions; do not add a `ROLE_` prefix in that same call.

The example primarily tests authorization and payloads with established principals. It does not prove real system authentication such as JWTs, SSO, or passwords is configured properly. Add authentication-path tests if requirements protect that layer.

## 7. Why check both specific fields and the full response?

Targeted endpoints confirm specific values are masked properly. However, a property can appear in multiple locations:

- Effective value of `/env/{property}`.
- Contributing property sources in the response.
- `properties` and `inputs` of `configprops`.
- Metadata or extra fields generated by implementations.

Therefore the test asserts not only `$.property.value` but also scans the entire response body for the sensitive canary. For `configprops`, the test finds the bean by prefix rather than depending on an auto-generated context ID or bean name.

Full-response string scanning does not replace all data analysis. If an app transforms, encodes, or splits a sensitive value differently, write dedicated tests for that contract. For the sample ASCII canary strings, substring search catches ordinary raw copies.

An assertion “body contains no secret” also does not prove the endpoint exists or works properly. Hence every check pairs status codes, baseline fixture assertions, and positive assertions for ordinary values.

## 8. Proving admins are not simply seeing everything masked

Suppose everyone receives asterisks because `show-values=never` was applied unintentionally. Tests asserting “admin cannot see secret” still pass, yet the policy allowing admins to view ordinary config is broken.

The essential test pair is:

```text
CONFIG_ADMIN sees PUBLIC_VALUE
AND CONFIG_ADMIN does not see SECRET_VALUE
```

This proves the raw-value viewing branch genuinely works while secret redaction stays enforced.

Similarly, auditors must be verified hitting a valid endpoint with HTTP `200` and receiving masked values. Getting only `403` proves URL authorization, not redaction for authorized readers.

## 9. Testing naming variants and data structures

Beyond the minimal suite, expand fixtures to reflect real application data:

| Data form | What to check |
|---|---|
| kebab-case/camelCase/underscore names | Do masking rules match every supported representation? |
| Nested maps or lists | Could sensitive keys appear on another path? |
| Connection URLs | Are credentials embedded inside a single value? |
| Dedicated secret property sources | Should the whole source be masked instead of guessing per key? |
| Default and overridden values | Could raw copies in overridden sources leak? |
| Empty or null values | Do endpoints and sanitizers handle them reliably? |

Do not add huge lists of broad keywords without checking impact. Masking too little leaks data; masking too broadly hides diagnostic info and pushes operators toward uncontrolled reading paths.

For composite values like URLs, masking the entire value is often safer than attempting partial password replacement with fragile regexes. Policies must be tested against actually accepted formats.

## 10. Testing role switching and caching

Calling as admin and then auditor on the same URL helps detect unmasked data reused across callers. Yet MockMvc tests verify only components inside that context.

If the deployment path caches at a gateway, reverse proxy, or CDN, run smoke tests through that layer to verify:

- Sensitive responses are not cached and shared unexpectedly.
- Authentication is not stripped or altered wrongly by proxies.
- Endpoints are not routed onto a less-protected path.
- Proxy debug logging does not dump raw bodies.

Test both admin→auditor and auditor→admin sequences when caches exist. Do not treat cache headers or a single local test as proof for every intermediate tier.

When an app has custom caching for diagnostic data, verify whether it stores raw data or per-user filtered responses. Caching a privileged user's response and serving it to another user is a data authorization bug.

## 11. Do not let the test suite itself leak data

Even with synthetic canaries, build safe habits for CI:

- Avoid `andDo(print())` or logging entire responses on paths that could carry real data.
- Never put real credentials in annotations, snapshots, or expected JSON files.
- When anti-leak assertions fail, report canary/endpoint/role rather than printing the entire body.
- Save diagnostic artifacts only when access scope and retention policies are clear.
- Check fixture sources before running to avoid accidentally pulling non-test environments.

The `assertNoSecret` helper checks a boolean so failures need not dump bodies. Other JSON assertions operate strictly on defined synthetic data.

If a real secret ever appears in artifacts or logs, editing assertions does not remediate the exposed data. Follow your organization's incident and credential-rotation procedures; the lesson's goal is avoiding real data from the start.

## 12. Limits of sanitization

Masking values does not necessarily hide property names, property source names, origins, file paths, or internal structure. A response full of asterisks can still reveal metadata that should not be public.

If the requirement is hiding configuration structure altogether from a role, blocking endpoint access or not exposing the endpoint is far better than masking values alone.

Additionally:

- Health details have their own visibility policy; do not assume a `HealthIndicator` putting a secret into details is automatically scrubbed by `env` sanitizers.
- Custom endpoints must explicitly curate returned fields and enforce corresponding policies.
- Logfiles, heap dumps, and thread dumps have different data profiles outside the guarantees of `env`/`configprops` tests.
- For JMX, endpoint authorization differs from HTTP; Spring Boot documentation describes JMX users as authorized in this mechanism. Manage and test JMX separately if enabled. [Authorization scope of sanitizable endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)

Therefore, tie your test suite to the actual list of exposed endpoints and channels, not merely to a sanitizer bean sitting in the context.

## 13. Protecting real project configuration

The sample test defines policy inline so readers can follow every step. When applying to a real application, preserve what needs protection:

1. Use the real security chain or a test config explicitly proving the same contract.
2. Keep `show-values`, roles, and exposure from the profile under test.
3. Replace only sensitive values with canaries and isolate unrelated dependencies.
4. Do not import a sanitizer yourself in tests if the goal is verifying production registered that sanitizer.
5. Verify real base paths and management ports with smoke tests when separated.
6. Include all sensitive-data endpoints the application actually exposes.

A test importing a sanitizer while production forgot to configure it can pass without protecting deployments. That is the difference between a learning fixture and a repository regression integration test.

Do not rely on configuration properties from older versions as though they definitely take effect in the current version. When upgrading Spring Boot, re-verify endpoint behavior and keep tests asserting policy outcomes rather than merely checking whether a YAML file contains a key.

## 14. Common mistakes

| Symptom | Cause to check | Remedy |
|---|---|---|
| Test sees no secret yet fixture never bound | Input data absent | Establish baseline in `Environment` or `ConfigurationProperties` |
| Auditor receives raw values | Roles omitted, overly broad role, or `always` enabled | Check endpoint config and principals |
| Admin sees secret too | Sanitizer unregistered or doesn't match actual key | Check bean, key formats, and export paths |
| `env` right yet `configprops` wrong | Configured only one endpoint or transformed key names | Test each endpoint and key format separately |
| URL returns 403 so assumed redaction works | Never reached data-visibility branch | Also test a user allowed onto the endpoint with masked values |
| One field masked, body still has copy | Multiple export locations or custom metadata | Scan full body for canary and add structured assertions |
| Admin then auditor get same raw response | Shared cache ignoring authorization | Inspect app and proxy caching |
| Test passes yet prod leaks | Test overrode policy or imported missing prod config | Test real config per deployment profile |
| CI logs print full config | Debug dumps or assertions printing full response | Trim logging and use canaries only |
| Values masked yet metadata leaks | Masking covers values only | Tighten access permissions or exposure per requirements |

## 15. Hands-on exercise

Use canary data to build a matrix test suite:

1. Confirm canaries exist in bound fixtures.
2. Verify anonymous and wrong roles are denied per contract.
3. Verify auditor receives HTTP success with values masked.
4. Verify admin sees an ordinary value yet still cannot see the secret.
5. Cover targeted `env`, full `env`, and `configprops`.
6. Add at least one key/structure variant used by your real app.
7. Test role-switching order and inspect system-scope caches.
8. In the lab, remove the sanitizer and confirm the admin-secret test catches the regression; restore afterward.
9. Evaluate whether failing tests could dump responses into logs.

Never pull real secrets for final verification. Canaries suffice to prove value flow once fixture binding and authorization branches are verified.

## 16. Completion criteria

The test suite meets its goal when:

- There is a clear matrix separating URL access from value visibility.
- Test data consists of synthetic canaries proven to be loaded.
- There are positive assertions for admin ordinary values and anti-leak assertions per role.
- Both specific JSON paths and full responses of relevant endpoints are checked.
- Sanitizers cover all policy-mandated key/value shapes, not just one convenient test name.
- Role switching, caching, and alternate channels are evaluated within deployment scope.
- The test suite introduces no data-leak channels in logs or artifacts.
- Production configuration has proper regression tests beyond self-contained examples.

Per-role value masking is a response-content contract, not just asterisks appearing on screen. Only when access control, visibility branches, and input data are all verified can your suite catch an accidental change broadening configuration visibility.