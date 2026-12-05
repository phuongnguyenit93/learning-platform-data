# Testing Configuration Precedence, RBAC Permissions, and Management Endpoints

In the **Compatibility and Upgrades** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you through building regression tests for three areas prone to change during upgrades: effective configuration sources, Kubernetes API permissions, and management endpoint accessibility.

An application that starts up successfully may still use wrong default values, hold broader permissions than intended, or accidentally expose a sensitive endpoint. The test suite must prove both allowed actions and actions that must be denied.

API examples use Spring Cloud Kubernetes **3.3.x/Fabric8**; Actuator and Spring Security examples use **Spring Boot 3.5.x, Spring Security 6.5.x** as the baseline. Before applying, select a compatible Spring Cloud BOM and cross-check documentation for your exact versions. Do not mix settings across branches merely because property names look similar.

The code snippets are samples for practicing in a learning environment, not results already run on your cluster. Use only dummy data when creating configuration conflicts or verifying value sanitization.

## 1. Separate Three Contracts to Test

| Contract | Test question | Appropriate evidence |
| --- | --- | --- |
| Configuration precedence | Where does a property come from, which source wins, and is the type right? | Test values, source or origin, and behavior of consuming beans |
| Kubernetes RBAC | Which operations on which resources is the application identity allowed to perform? | ServiceAccount authorization checks and real API calls |
| Management endpoints | Does the endpoint exist, is it exposed, protected, and reachable over the right network path? | HTTP tests, Spring Security, probes, and deployment access paths |

These are separate layers. A Kubernetes Role allowing ConfigMap reads does not grant a role to call `POST /actuator/refresh`. An operator able to call Actuator also does not prove the JVM has permission to read Secrets.

```mermaid
flowchart LR
    R["ConfigMap or Secret"] --> A["Kubernetes API"]
    A -->|"ServiceAccount and RBAC"| P["Provider in application"]
    P --> E["Spring Environment"]
    E --> B["Beans and business behavior"]
    C["Operator or Configuration Watcher"] -->|"Network and HTTP authentication"| S["Spring Security"]
    S --> M["Actuator Endpoints"]
    M -->|"If a matching refresh mechanism exists"| B
```

Divide testing into three levels:

- Inside the Spring process: loading configuration, type conversion, mappings, and HTTP authorization rules.
- Against real Kubernetes in a test environment: API sources, ServiceAccount, and namespace scope.
- Against the real deployment: Service, Ingress, management port, probes, and Watcher flow.

One testing level does not fully replace the others.

## 2. Prepare a Test Dataset That Distinguishes Sources

Examples use the `orders-api` application, `upgrade-lab` namespace, `orders-config` ConfigMap, and `orders-api` ServiceAccount. Assume the learning namespace already exists; the `upgrade-other` namespace for cross-namespace access checks is also prepared beforehand.

Required dependencies depending on the sample include Spring MVC, Actuator, Spring Security, the `spring-cloud-starter-kubernetes-fabric8-config` starter, plus `spring-boot-starter-test` and `spring-security-test` for testing. Keep one Kubernetes client family in the application. [Spring Cloud Kubernetes Starters](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/getting-started.html)

### 2.1. Shared Configuration of the Test Application

Place in `application.yaml`:

```yaml
spring:
  application:
    name: orders-api
  jmx:
    enabled: false
  cloud:
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: false
      discovery:
        enabled: false

verification:
  marker: from-jar
  limit: 5

management:
  endpoints:
    access:
      default: none
    web:
      exposure:
        include: health,refresh
  endpoint:
    health:
      access: read-only
      show-details: never
      probes:
        enabled: true
    refresh:
      access: unrestricted
    env:
      show-values: never
    configprops:
      show-values: never
```

The sample permits the `health` and `refresh` endpoints to participate in the test suite. `access: unrestricted` is the endpoint's access level, **not** permission for anonymous users; Spring Security in section 6 governs callers.

JMX is disabled to narrow the sample scope. In systems with JMX, test that channel separately; the HTTP exposure list does not replace JMX policy. Management properties must be verified against the exact Boot branch. [Spring Boot 3.5 Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html)

### 2.2. Profile for Reading a ConfigMap via API

Place in `application-upgrade-api.yaml`:

```yaml
spring:
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        name: orders-config
        namespace: upgrade-lab
        include-profile-specific-sources: false
        fail-fast: true
        retry:
          enabled: false
```

Enable the `upgrade-api` profile only when testing the Kubernetes source. Do not simultaneously enable legacy bootstrap. In the sample, profile-specific additional source lookups are disabled so only one ConfigMap needs to be compared.

The ConfigMap uses non-sensitive data:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config
  namespace: upgrade-lab
data:
  verification.marker: "from-configmap"
  verification.limit: "25"
```

If the real application uses multiple `sources`, prefixes, labels, or profile-specific resources, add corresponding test cases. Do not shrink the source set during testing and conclude production configuration stayed intact. [Selecting and Processing ConfigMaps](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html)

## 3. Testing Configuration Precedence Using Conflicting Values

### 3.1. Declare Expected Results Before Running

| Case ID | Input | Expected `marker` | Expected `limit` |
| --- | --- | --- | --- |
| C01 | API source disabled, no external overrides | `from-jar` | `5` |
| C02 | API profile enabled, valid ConfigMap | `from-configmap` | `25` |
| C03 | Same as C02, plus `VERIFICATION_MARKER=from-env` | `from-env` | `25` |
| C04 | Same as C03, plus `--verification.marker=from-cli` | `from-cli` | `25` |
| C05 | Required source fails to load | Follows defined failure policy | Does not silently serve with wrong defaults |
| C06 | Source has `verification.limit=not-a-number` | Detects conversion or validation error | Rejects invalid configuration |

In Config Data, imported sources take higher precedence than the document declaring the import; environment variables and command-line arguments can override further. When multiple import locations appear in one list, later entries take precedence over earlier ones. [Kubernetes Config Data Source Precedence](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html#_property_source_precedence)

Keep source-activation settings such as application name, namespace, and import where they are available before loading. A source-selection value residing solely inside the unlocated ConfigMap itself will not help the client locate that source.

### 3.2. Integration Test Example for One Specific Case

The sample below tests C02. Place the test class in a package where `@SpringBootTest` finds the application class:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("upgrade-api")
class KubernetesConfigurationContractIT {

    @Autowired
    Environment environment;

    @Test
    void configMapOverridesPackagedDefaults() {
        assertThat(environment.getRequiredProperty("verification.marker"))
            .isEqualTo("from-configmap");

        assertThat(environment.getRequiredProperty(
            "verification.limit", Integer.class
        )).isEqualTo(25);
    }
}
```

This is an integration test: the test process needs access to the test cluster with explicitly provided credentials. Do not mock the provider or inject those exact two expected values into `@TestPropertySource`, because the test would then pass even if the ConfigMap never loaded.

If the test runs on an operator's workstation, it verifies the test process's identity. To evaluate the Pod's actual ServiceAccount, add tests on the deployed workload or run the test process in an environment using that identity.

`RANDOM_PORT` starts a real web context; `MockMvc` in section 7 uses a mock web context to test HTTP in-process. They cover different scopes. [Spring Boot Test Modes](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)

### 3.3. Prevent Test Sources From Masking Real Source Bugs

Test-supplied properties can carry high precedence. Check places such as `@SpringBootTest(properties=...)`, `@DynamicPropertySource`, CI environment variables, and startup arguments.

For C03 and C04, alter the process inputs and write matching assertions; do not keep C02's assertions and call it a different run. Besides values, verify the effective source via origin diagnostics or log settings suited to test data. [Configuration Precedence and Test Sources](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html)

When enabling both ConfigMap and Secret on the 3.3 branch, add a dedicated conflict case: the documentation specifies that ConfigMap takes higher precedence than Secret when keys collide. Create only dummy data for this case; do not put real passwords in a ConfigMap to test it. [Order of ConfigMaps and Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/order_of_configMaps_and_secrets.html)

Finally, confirm business beans or clients actually use the configuration just verified. A right `Environment` is insufficient if a singleton cached a copy of an old value.

## 4. Testing RBAC Against the Actual ServiceAccount

### 4.1. Grant Exact Permissions for the Fixture

The example only reads a ConfigMap at startup; it does not use the Secret API, discovery, or in-JVM event watching:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: upgrade-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: upgrade-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-config-reader-binding
  namespace: upgrade-lab
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: upgrade-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-config-reader
```

The Deployment must specify `serviceAccountName: orders-api`. For clients using in-cluster credentials, ensure the token provisioning mechanism is properly configured.

This Role allows reading ConfigMaps across the entire namespace, not just `orders-config`. Do not add `resourceNames` to a Role that still needs `list` and assume it restricts access as intended; query types and client behavior must be verified. [Role, RoleBinding, and resourceNames Semantics](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)

Do not open Secret permissions or write permissions just to get a startup test passing. For applications with `DiscoveryClient` or Watcher, build a separate resource and verb contract matching actually enabled features. [Spring Cloud Kubernetes Component Permissions](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/security-service-accounts.html)

### 4.2. Positive and Negative Permission Matrix

| Case ID | Operation by `orders-api` | Expectation in fixture |
| --- | --- | --- |
| R01 | `get configmaps/orders-config` in `upgrade-lab` | Allowed |
| R02 | `list configmaps` in `upgrade-lab` | Allowed |
| R03 | `list configmaps` in `upgrade-other` | Denied |
| R04 | `get` or `list secrets` in `upgrade-lab` | Denied |
| R05 | `create secrets` in `upgrade-lab` | Denied |
| R06 | `update configmaps/orders-config` | Denied |
| R07 | `watch configmaps` when fixture does not use watch | Denied |

R07 reflects the fixture contract only. If the real application needs watching, adjust the expectation to match the design and verify whether that permission is scoped to the right namespace.

Kubernetes RBAC is purely additive. A narrow Role does not revoke permissions already granted by another RoleBinding or ClusterRoleBinding. That is why negative cases are critical: they catch overly broad permissions left over from another group or binding.

### 4.3. Invoke can-i With the Appropriate Identity and Groups

The following commands use Bash:

```bash
SA_ID=system:serviceaccount:upgrade-lab:orders-api

AS_ARGS=(
  "--as=$SA_ID"
  "--as-group=system:authenticated"
  "--as-group=system:serviceaccounts"
  "--as-group=system:serviceaccounts:upgrade-lab"
)

kubectl auth can-i get configmaps/orders-config -n upgrade-lab "${AS_ARGS[@]}"
kubectl auth can-i list configmaps -n upgrade-lab "${AS_ARGS[@]}"
kubectl auth can-i list configmaps -n upgrade-other "${AS_ARGS[@]}"
kubectl auth can-i get secrets/orders-db -n upgrade-lab "${AS_ARGS[@]}"
kubectl auth can-i list secrets -n upgrade-lab "${AS_ARGS[@]}"
kubectl auth can-i create secrets -n upgrade-lab "${AS_ARGS[@]}"
kubectl auth can-i update configmaps/orders-config -n upgrade-lab "${AS_ARGS[@]}"
kubectl auth can-i watch configmaps -n upgrade-lab "${AS_ARGS[@]}"
```

The first two lines expect `yes`; the remaining lines expect `no` under the sample contract. Permission checks do not need to print Secret contents or perform write operations.

The operator running the command must hold impersonation permissions for the impersonated user and groups. An "impersonation not allowed" error is a test-step failure, not a passing negative RBAC case. [kubectl auth can-i Command](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/)

In CI, distinguish three outcomes: allowed, policy-denied as expected, and unevaluated due to tool/credential error. Do not use a rule that treats "any non-zero exit code as a valid denial."

### 4.4. Cross-Check Against Real Access

`can-i` evaluates authorization for the queried operation; it does not prove the Pod's token is valid, the JVM targets the right cluster, or the network path to the API server is open.

After R01/R02, start a new Pod with the exact ServiceAccount and verify C02. When inducing a permission error in a test namespace, inspect the identity, verb, resource, and namespace in the 403 response. For 401, check authentication; for timeouts or TLS errors, check connectivity and CA configuration.

If the application receives Secrets via volumes or environment variables, the ServiceAccount lacking Secret API read permission may be the intended design. Do not force every application to pass a Secret API read test just because it consumes Secret data.

## 5. Define the Management Endpoint Contract

Whether an endpoint can be invoked depends on several conditions:

1. The endpoint and operation are provided by dependencies/configuration.
2. The `access` level permits that operation.
3. The endpoint is exposed over HTTP or the corresponding channel.
4. The request passes authentication, authorization, and CSRF controls.
5. The caller can actually reach the right port and path.

In Boot 3.5, a disallowed `access` level can exclude the endpoint from the context; `read-only` disallows write operations. Simply adding an endpoint to `exposure` does not guarantee it can be invoked. [Actuator Access and Exposure](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.access)

For this lesson's fixture, the HTTP contract is:

| Case ID | Request | Expectation |
| --- | --- | --- |
| E01 | Anonymous `GET /actuator/health` when app is healthy | 200, no sensitive details leaked |
| E02 | Anonymous `GET /actuator/health/liveness` | 200 when liveness passes |
| E03 | Anonymous `GET /actuator/health/readiness` | Reflects actual readiness |
| E04 | Anonymous POST refresh, with valid CSRF token in test | 401 |
| E05 | Authenticated but missing role, POST refresh with CSRF | 403 |
| E06 | Has role but missing CSRF token | 403 under the sample policy |
| E07 | Has role and valid CSRF, POST refresh | 200 when endpoint functions normally |
| E08 | Authenticated operator calls `GET /actuator/env` | 404 because unexposed in fixture |
| E09 | Authenticated operator calls `GET /actuator/configprops` | 404 because unexposed in fixture |

These HTTP codes correspond to the sample configuration in section 6. In another system, an upstream security layer might return 401/403 before a request reaches the endpoint mapping. Do not conclude an endpoint is disabled solely because an anonymous request was rejected.

## 6. Spring Security Policy Example for the Fixture

The Servlet sample below runs Actuator on the same port as the application, default base path `/actuator`, HTTP Basic for testing, and keeps CSRF defaults intact. Real identities must be supplied by the environment's authentication mechanism; do not hardcode passwords in code.

```java
import jakarta.servlet.DispatcherType;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class UpgradeFixtureSecurity {

    @Bean
    SecurityFilterChain fixtureSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
                .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
                .requestMatchers(
                    HttpMethod.GET,
                    "/actuator/health",
                    "/actuator/health/liveness",
                    "/actuator/health/readiness"
                ).permitAll()
                .requestMatchers(
                    HttpMethod.POST, "/actuator/refresh"
                ).hasRole("CONFIG_REFRESH")
                .requestMatchers("/actuator/**").authenticated()
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

`hasRole("CONFIG_REFRESH")` checks the `ROLE_CONFIG_REFRESH` authority; this is an application role, not a Kubernetes Role.

The sample intentionally denies routes outside the fixture. When applying to a project with business APIs, merge matching policies so business endpoints are not accidentally blocked. If multiple filter chains exist or management port/base path changes, re-test matchers and which chain actually handles the request. [Spring Security HTTP Authorization Rules](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/authorize-http-requests.html)

Do not disable CSRF globally just to make one POST test stop returning 403. For Watcher or machine clients, design an appropriate authentication and CSRF handling mechanism and verify the real flow. `with(csrf())` in `MockMvc` does not provide a token to Watcher on the cluster.

## 7. Testing Endpoints With MockMvc

The sample uses the shared configuration from section 2 without enabling the `upgrade-api` profile; therefore, no Kubernetes calls are needed to verify HTTP policy.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ManagementEndpointContractTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCanReadMinimalHealth() throws Exception {
        mvc.perform(get("/actuator/health"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.status").value("UP"))
            .andExpect(jsonPath("$.components").doesNotExist());
    }

    @Test
    void anonymousCannotRefreshEvenWithCsrf() throws Exception {
        mvc.perform(post("/actuator/refresh").with(csrf()))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(roles = "VIEWER")
    void viewerCannotRefresh() throws Exception {
        mvc.perform(post("/actuator/refresh").with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "CONFIG_REFRESH")
    void refreshRoleStillNeedsCsrf() throws Exception {
        mvc.perform(post("/actuator/refresh"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "CONFIG_REFRESH")
    void authorizedCallerCanReachRefresh() throws Exception {
        mvc.perform(post("/actuator/refresh").with(csrf()))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(roles = "CONFIG_REFRESH")
    void diagnosticEndpointsRemainUnexposed() throws Exception {
        mvc.perform(get("/actuator/env"))
            .andExpect(status().isNotFound());

        mvc.perform(get("/actuator/configprops"))
            .andExpect(status().isNotFound());
    }
}
```

The anonymous POST case intentionally includes a valid CSRF token to isolate authentication testing. The valid-role case without a token tests CSRF independently; combining both conditions can misattribute a 403 status. [Testing CSRF With MockMvc](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/csrf.html)

`@WithMockUser` places a test identity into `SecurityContext`. It tests authorization for that identity; it does not verify real passwords, JWTs, certificates, or operator login flows. Real HTTP authentication tests in the deployment environment are still required. [Mock Identities in Spring Security Test](https://docs.spring.io/spring-security/reference/6.5/servlet/test/method.html)

The health test assumes a healthy test environment; if health indicators exist for external services, prepare dependencies or adjust the contract explicitly. Do not mock away the entire security layer to make assertions pass.

A 200 on refresh only confirms an authorized caller reached the operation in the fixture. To prove refresh actually takes effect, test configuration updates and consuming behavior in section 9.

### Checking Against Data Leaks When Diagnostics Are Temporarily Enabled

In a dedicated diagnostic profile, you can enable `env` or `configprops` with read-only access and `show-values: never`. Inject an easily recognizable dummy value, query as an authorized operator, and verify:

- The response comes from the right endpoint and actually contains the diagnostic property entry.
- The dummy string does not appear in plaintext in the response.
- Error logs, request logs, and CI reports also do not contain that string.
- The diagnostic profile is absent from normal rollout configurations.

Using a dummy value verifies sanitization without putting real Secrets into reports. Avoid asserting merely "string absent" on a 401 or 404 response, as value masking was never exercised in that case.

## 8. Testing Network Paths and Pod Health

`MockMvc` does not open network ports. A request through `kubectl port-forward` also does not prove Service, Ingress, or `NetworkPolicy` paths behave the same as real callers.

Verify each path present in your design separately:

| Access path | What must be confirmed |
| --- | --- |
| Kubelet to Pod probes | Correct port, path, status, and startup timing |
| Operator via management channel | Real authentication mechanism and accepted role |
| Watcher Pod to application | Connectivity, identity, and ability to invoke refresh |
| Regular Pod without management privileges | Cannot reach unintended management operations |
| Public Ingress | Only intended endpoints are exposed externally |

`NetworkPolicy` controls connectivity according to the network plugin's capabilities; it does not replace HTTP authentication and authorization. A policy declared in manifests must also be verified with traffic from actual sources. [NetworkPolicy in Kubernetes](https://kubernetes.io/docs/concepts/services-networking/network-policies/)

### Testing Probes Against the Contract

In the fixture, probes can use:

```yaml
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
```

This is a container configuration snippet; add a `startupProbe` and timing budgets tailored to application characteristics. If management uses a separate port, update probe ports accordingly and also verify serving capability on the business port.

Liveness should not depend solely on database or Kubernetes API availability, because external failures can trigger restart loops. Readiness must reflect the application's traffic-acceptance policy. Passing management probes does not prove business APIs can serve traffic. [Spring Boot Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes)

During failure testing, confirm readiness transitions as expected and the Service stops sending traffic to unready Pods. Record both Events and restart counts; `Running` status does not mean `Ready`. [Pod Lifecycle and Probes](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#container-probes)

## 9. Testing the Full Configuration Update Flow

If the system uses Configuration Watcher, run an end-to-end case after the three independent test groups pass:

1. Start replicas with the first test configuration version.
2. Confirm initial markers and business behavior on every replica.
3. Update the ConfigMap with a new dummy value.
4. Confirm Watcher detects the right source and notifies the right application.
5. Confirm management requests are authenticated/authorized properly.
6. Wait until target beans or clients pick up the new configuration within the set deadline.
7. Confirm an unauthorized caller still cannot perform the same operation.

With ConfigMap `orders-config` and application `orders-api`, verify label `spring.cloud.kubernetes.config: "true"` and application mapping via annotation `spring.cloud.kubernetes.configmap.apps: "orders-api"` when using this 3.3 branch mechanism.

Watcher has its own ServiceAccount and permissions. A Watcher that can read ConfigMaps yet gets HTTP 401/403 from the application is a different failure from the application lacking source-read permissions. Also check custom management ports/paths if configured. [Configuration Watcher and Refresh Targets](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html)

Do not stop at logs saying "event received" or HTTP 200. Refresh must reach refresh-capable beans; connection pools and stateful resources may require separate procedures. With volumes, account for projection sync latency before reloading. [Refresh Scope and Spring Cloud Endpoints](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html)

The Security sample in section 6 retains CSRF. A real Watcher will not automatically carry a token generated by `MockMvc`; if machine-to-machine flows require a different policy, implement that policy with proper credentials and re-run both allowed and denied cases.

If the system does not use dynamic updates, test the alternative rollout workflow and keep `refresh` unexposed in operational configuration. Unnecessary endpoints are not a requirement for using Spring Cloud Kubernetes.

## 10. Embedding Evidence Into the Upgrade Process

Run the exact same contract on the current version and the planned target version. Keep test data, namespaces, permissions, and HTTP inputs stable so comparisons remain meaningful.

Verification steps can be divided into:

1. Spring configuration tests and endpoint policy tests in CI.
2. Positive/negative RBAC checks on the test cluster.
3. API source checks with the real deployment identity.
4. Probe checks, management access path checks, and refresh or rollout flows.
5. Canary execution and observation before expanding rollout.

Report using this template:

| Evidence field | Sample information |
| --- | --- |
| Case ID | `C02`, `R04`, `E07` |
| Versions and artifacts | BOM set, image digest, build ID |
| Inputs | Profile, source names, namespace, non-sensitive test variables |
| Identity | ServiceAccount or operator role; do not record tokens |
| Expectation and result | Values, authorization decision, or HTTP status code |
| Source of evidence | Assertions, filtered logs, Events, or traces in test environment |
| Conclusion | PASS, FAIL, or unevaluated |

Do not turn a FAIL into a PASS by opening `include: "*"`, granting `cluster-admin`, disabling all security filters, or injecting expected values into a high-precedence test source. When a contract genuinely needs to change, state the reason clearly and update expected results intentionally.

When rolling back, restore compatible artifacts and configuration. Deployment history does not automatically revert ConfigMap/Secret contents modified in place; manage configuration versions or retain corresponding restoration snapshots. After rollback, re-run key checks for data sources, permissions, and endpoints.

## 11. Hands-On Lab and Completion Criteria

Perform each change in the learning namespace:

- Create a conflict between values in the JAR, ConfigMap, and environment; prove which source wins.
- Remove `list` permission when the client requires it; confirm the error is not mistaken for a missing ConfigMap.
- Create an extra binding in the test environment and use a negative test case to detect the broadened permission.
- Test an anonymous caller, a caller with the wrong role, and a caller with the right role missing CSRF.
- Enable `env` in a dedicated diagnostic profile and verify dummy values are masked.
- Trace a configuration change through to application behavior or perform a rollout onto new Pods.

After each injected failure, restore initial state before testing another scenario. Do not delete shared bindings or modify production namespaces to run exercises.

Confirm the upgrade test suite passes only when:

- Configuration cases prove accurate values, types, and effective sources.
- Required permissions are allowed while out-of-contract permissions remain denied.
- Tooling, impersonation, or connectivity errors are separated from valid denials.
- Necessary endpoints work for valid identities; unnecessary endpoints are not exposed unexpectedly.
- Sensitive values are masked and stay out of logs or test artifacts.
- Probes and real network access paths are tested outside `MockMvc`.
- Refresh or rollout flows reach application behavior, with evidence across affected replicas.
- The report clearly documents versions, observed outcomes, and any unverified areas.
