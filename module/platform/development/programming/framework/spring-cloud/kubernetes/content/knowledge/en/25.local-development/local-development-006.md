# Local Profile Independent of Kubernetes

## Objectives and Use Case

In the **Local Development** chapter of the **SPRING_CLOUD_KUBERNETES** module, not every run needs a cluster connection. When editing pricing rules, input validation, or HTTP handlers, you should be able to run the application from your IDE with test data, even without `kubectl` installed, without a `kubeconfig`, and without Kubernetes permissions.

This lesson builds a `local` profile for a quote calculation application. That profile uses file-based configuration and an in-memory product catalog. The same business logic can use an HTTP adapter under the `k8s` profile, while the local execution path does not initialize discovery, read ConfigMaps/Secrets via the API, or require Configuration Watcher.

After this lesson, you will be able to:

- Distinguish running outside the cluster while still using Kubernetes from running locally independent of Kubernetes.
- Separate configuration loaded early at startup from beans intended solely for the cluster.
- Choose configuration sources and local adapters instead of Kubernetes infrastructure.
- Test the application without credentials or a network path to the cluster.
- Recognize clearly which behaviors must be re-verified in a Kubernetes integration environment.

The examples use Spring Boot 3.5.x and the Config Data mechanism of Spring Cloud Kubernetes 3.3.x. When applying to another project, use a Spring Cloud BOM compatible with that project's Spring Boot version and cross-check properties for the version in use.

## 1. Defining "Independent of Kubernetes" Accurately

A `local` profile meets the bar when the application can start up and execute the selected business flow without needing:

- Connection to the Kubernetes API or DNS resolution of the API server name.
- A `kubeconfig`, `ServiceAccount` token, or cluster client certificate.
- RBAC permissions to read Services, Pods, ConfigMaps, or Secrets.
- Internal DNS such as `catalog.namespace.svc.cluster.local`.
- Running `kubectl port-forward` to an in-cluster service.
- A Configuration Watcher controller sending refresh notifications.

This is runtime independence when **running the application**. The first build may still require network access to download Maven dependencies; for completely offline builds, dependencies must be prepared separately.

Comparing three development approaches:

| Run mode | Config source | How dependent services are called | Requires Kubernetes |
| --- | --- | --- | --- |
| Local JVM using `kubeconfig` | Can read ConfigMaps/Secrets via API | Discovery, Ingress, VPN, or `port-forward` | Yes |
| Local profile using HTTP stub | Local files and environment variables | Loopback URL of a stub running on the machine | No cluster needed, but requires a stub process |
| Local profile using in-memory data | Local files and sample data | Calls an adapter in the same JVM | No |

This lab selects the last row for a minimal, repeatable execution path. When you need to verify HTTP contracts, you can swap the in-memory adapter for an HTTP stub while keeping the same Kubernetes isolation principle.

## 2. Separating Dependencies at Two Distinct Phases

Simply adding `@Profile("k8s")` to a service is rarely enough. Two phases must be addressed:

| Phase | Dependencies that may appear | How to separate |
| --- | --- | --- |
| Early config loading | `spring.config.import=kubernetes:`, bootstrap, external config files | Place cluster-only configuration into a dedicated profile |
| Bean creation and runtime | `KubernetesClient`, `DiscoveryClient`, HTTP clients using service IDs, scheduled watchers | Split adapters/beans by profile and disable unused features |

Config Data is processed before business beans are created. If the shared configuration file still declares a Kubernetes import, putting a profile annotation on a controller will not eliminate that configuration-loading path. The import mechanism is described in [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

Design of the example:

```mermaid
flowchart TD
    API["GET /quotes/{sku}"]
    GATEWAY["CatalogGateway"]
    LOCAL["local adapter: in-memory Map"]
    REMOTE["k8s adapter: HTTP to catalog"]
    LOCALCFG["application-local.yml"]
    K8SCFG["application-k8s.yml"]
    KAPI["Kubernetes API / ConfigMap"]

    API --> GATEWAY
    GATEWAY -->|"profile local"| LOCAL
    GATEWAY -->|"profile k8s"| REMOTE
    LOCALCFG --> LOCAL
    K8SCFG --> REMOTE
    K8SCFG -->|"only when profile k8s is selected"| KAPI
```

The controller depends on `CatalogGateway`, not directly on `DiscoveryClient` or a Kubernetes client. The adapter decides where data comes from.

## 3. Organizing Configuration Files

In the practice application, use this structure:

```text
src/main/resources/
├── application.yml
├── application-local.yml
└── application-k8s.yml
```

The paths and code snippets in this lesson are instructions for building the sample application. They do not require changing system configuration or your machine's `kubeconfig`.

### Shared Configuration Contains Only Shared Values

Contents of `application.yml`:

```yaml
spring:
  application:
    name: checkout-service

server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health
```

The shared file must not contain:

- `spring.config.import: "kubernetes:"`.
- Service URLs resolvable only inside the cluster.
- Tokens or namespaces required for local runs.
- `spring.profiles.active: k8s` or profile includes that pull Kubernetes into every environment.

This lesson requires selecting a profile explicitly at startup. Do not make `local` an implicit fallback for a misconfigured deployment.

### The local Profile Declares Everything Needed Locally

Contents of `application-local.yml`:

```yaml
server:
  address: 127.0.0.1

spring:
  main:
    cloud-platform: NONE
  cloud:
    discovery:
      enabled: false
      client:
        health-indicator:
          enabled: false
        composite-indicator:
          enabled: false
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: false
      secrets:
        enabled: false
      reload:
        enabled: false

management:
  health:
    kubernetes:
      enabled: false

demo:
  message: "Test data in local JVM"
```

Different control layers serve different purposes:

| Setting | Purpose |
| --- | --- |
| `spring.main.cloud-platform=NONE` | Do not treat this run as a Kubernetes platform in relevant auto-configuration conditions |
| `spring.cloud.kubernetes.discovery.enabled=false` | Disable Spring Cloud Kubernetes discovery implementation if present on classpath |
| `spring.cloud.discovery.enabled=false` | Disable Spring Cloud-level service discovery on a path that needs no discovery |
| `config.enabled=false`, `secrets.enabled=false` | Disable the corresponding Kubernetes PropertySources |
| `reload.enabled=false` | Disable reload mechanics in the app for the illustrative version line |
| Corresponding health indicators set to `false` | Prevent local health from depending on discovery checks or Pod metadata |
| `server.address=127.0.0.1` | Bind the local HTTP server strictly to loopback |

Starting with Spring Cloud Kubernetes 3.x, the legacy `spring.cloud.kubernetes.enabled` property is no longer how Kubernetes awareness is toggled. Use `spring.main.cloud-platform` per [Kubernetes Ecosystem Awareness](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/kubernetes-awareness.html).

Spring Cloud-level discovery switches and health indicators are documented in [Spring Cloud Commons](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html). Disabling the Pod Health Indicator uses `management.health.kubernetes.enabled=false` per the [Pod Health Indicator documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/pod-health-indicator.html).

These switches govern the corresponding integrations. They do not stop custom code from calling `new KubernetesClientBuilder().build()`, reading `kubeconfig`, or opening network connections. Custom beans must still be isolated to the right profile.

### The k8s Profile Keeps Cluster-Specific Settings Separate

For comparison, `application-k8s.yml` can contain:

```yaml
spring:
  main:
    cloud-platform: KUBERNETES
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: true
        name: checkout-service
        namespace: ${K8S_NAMESPACE}
        include-profile-specific-sources: false
        fail-fast: true
      secrets:
        enabled: false
```

This is an example deployment choosing **ConfigMap via API and Service calls via DNS**. It does not use `DiscoveryClient`, so discovery remains disabled. If your application genuinely requires discovery, configure and grant permissions for that feature separately.

The Deployment must explicitly select the `k8s` profile and supply `K8S_NAMESPACE`. The profile name `k8s` is an application convention, not a built-in Spring keyword. Spring Cloud Kubernetes may activate a profile named `kubernetes` when running in a Pod; do not assume that profile automatically activates your custom `k8s` profile.

The import lives solely in the cluster-specific file, so a `local` run does not load ConfigMaps prior to bean creation. Config Data and legacy bootstrap mechanisms must not be mixed; see [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

## 4. Selecting Dependencies Based on Artifact Needs

Prepare a Spring Boot project with dependency management and a compatible Spring Cloud BOM. The example needs these dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
    </dependency>
</dependencies>
```

The snippet above is the dependencies block, not the entire `pom.xml`. The project needs a Spring Boot parent or equivalent configuration, the Spring Cloud BOM, and the Spring Boot Maven plugin if you want to build an executable JAR.

The Kubernetes Config starter is included in the artifact because the `k8s` profile uses it. The `local` profile still runs without calling Kubernetes when configuration and beans are properly separated. You do not need to strip dependencies in a separate build just to switch runtime environments.

If an application uses only mounted config files and Service DNS, it may not need the Kubernetes Config or `DiscoveryClient` starters at all. If a project includes a discovery starter, the local flags above must still be checked for that client implementation. Do not select the `all` starter simply because the application can deploy to Kubernetes.

## 5. Complete Example for the Local Business Flow

Create `CheckoutApplication.java` in the `com.example.checkout` package of the sample application:

```java
package com.example.checkout;

import java.math.BigDecimal;
import java.util.Map;
import java.util.Optional;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@SpringBootApplication
public class CheckoutApplication {

    public static void main(String[] args) {
        SpringApplication.run(CheckoutApplication.class, args);
    }

    public record Product(String sku, BigDecimal unitPrice) {
    }

    public record Quote(
            String sku,
            int quantity,
            BigDecimal unitPrice,
            BigDecimal total,
            String message) {
    }

    public interface CatalogGateway {
        Optional<Product> findBySku(String sku);
    }

    @Configuration(proxyBeanMethods = false)
    @Profile("local & !k8s")
    static class LocalCatalogConfiguration {

        @Bean
        CatalogGateway localCatalogGateway() {
            Map<String, Product> products = Map.of(
                    "spring-book",
                    new Product("spring-book", new BigDecimal("120000.00")),
                    "kubernetes-book",
                    new Product("kubernetes-book", new BigDecimal("180000.00")));

            return sku -> Optional.ofNullable(products.get(sku));
        }
    }

    @RestController
    static class QuoteController {

        private final CatalogGateway catalogGateway;
        private final String message;

        QuoteController(
                CatalogGateway catalogGateway,
                @Value("${demo.message}") String message) {
            this.catalogGateway = catalogGateway;
            this.message = message;
        }

        @GetMapping("/quotes/{sku}")
        public Quote quote(
                @PathVariable("sku") String sku,
                @RequestParam(name = "quantity", defaultValue = "1")
                int quantity) {

            if (quantity < 1) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_REQUEST,
                        "quantity must be greater than or equal to 1");
            }

            Product product = catalogGateway.findBySku(sku)
                    .orElseThrow(() -> new ResponseStatusException(
                            HttpStatus.NOT_FOUND,
                            "Product not found"));

            BigDecimal total = product.unitPrice()
                    .multiply(BigDecimal.valueOf(quantity));

            return new Quote(
                    product.sku(),
                    quantity,
                    product.unitPrice(),
                    total,
                    message);
        }
    }
}
```

The two products use illustrative VND prices; this is not a commercial price list. `BigDecimal` values are constructed from strings so arithmetic does not suffer from binary floating-point representation errors.

The local adapter holds fixed data, opens no sockets, reads no Kubernetes resources, and requires no separate catalog process. The controller still handles requests, validates quantities, handles missing products, and computes totals.

The `@Profile("local & !k8s")` expression allows this adapter to load only when `local` is active without `k8s`. Using profiles to select bean groups is covered in [Spring Framework Environment Abstraction](https://docs.spring.io/spring-framework/reference/core/beans/environment.html).

Do not mark the local adapter as `@Primary` to silently mask missing production adapters. When no matching profile is selected, failing to instantiate `CatalogGateway` catches configuration mistakes instead of silently running with sample data.

## 6. The Kubernetes Adapter Lives in a Separate Configuration

To complete the comparison, create `KubernetesCatalogConfiguration.java` in the same package of the sample application:

```java
package com.example.checkout;

import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Optional;

import com.example.checkout.CheckoutApplication.CatalogGateway;
import com.example.checkout.CheckoutApplication.Product;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
@Profile("k8s & !local")
class KubernetesCatalogConfiguration {

    @Bean
    CatalogGateway kubernetesCatalogGateway(
            @Value("${catalog.base-url}") String baseUrl) {

        HttpClient httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        JdkClientHttpRequestFactory requestFactory =
                new JdkClientHttpRequestFactory(httpClient);
        requestFactory.setReadTimeout(Duration.ofSeconds(3));

        RestClient client = RestClient.builder()
                .requestFactory(requestFactory)
                .baseUrl(baseUrl)
                .build();

        return sku -> {
            try {
                Product product = client.get()
                        .uri("/products/{sku}", sku)
                        .retrieve()
                        .body(Product.class);
                return Optional.ofNullable(product);
            } catch (HttpClientErrorException.NotFound ex) {
                return Optional.empty();
            }
        };
    }
}
```

The adapter assumes catalog exposes `GET /products/{sku}` returning JSON with `sku` and `unitPrice` fields. HTTP 404 is translated into an absent product; timeouts, connection failures, and server errors are not converted into sample data.

Under the `local` profile, this configuration is inactive and creates no business HTTP client. Using an interface does not mean swallowing real system errors to return a successful quote.

`RestClient` here is a plain HTTP client without `@LoadBalanced`. It uses the supplied URL; client mechanics and response handling are described in [Spring Framework REST Clients](https://docs.spring.io/spring-framework/reference/6.2/integration/rest-clients.html).

A ConfigMap **for the k8s deployment** might look like:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-service
  namespace: dev-playground
data:
  demo.message: "Configuration for Kubernetes environment"
  catalog.base-url: "http://catalog"
```

This example assumes the `catalog` Service is in the same namespace and serves HTTP on port 80. The Deployment sets `SPRING_PROFILES_ACTIVE=k8s`, passes `K8S_NAMESPACE=dev-playground`, and uses a ServiceAccount permitted to read the ConfigMap. These steps belong to the integration environment and are not needed to run the `local` path.

This lesson grants no RBAC permissions for `local` because `local` makes no API calls. Do not require developers to obtain cluster credentials just to start the quote flow.

## 7. Running Locally with an Explicitly Selected Profile

Run from the sample application directory containing the Maven Wrapper.

On Windows PowerShell:

```powershell
.\mvnw.cmd '-Dspring-boot.run.profiles=local' spring-boot:run
```

On Linux or macOS:

```bash
./mvnw -Dspring-boot.run.profiles=local spring-boot:run
```

If you already built an executable JAR, use your project's actual artifact name:

```powershell
java -jar '.\target\checkout-service.jar' --spring.profiles.active=local
```

In your IDE, set the program argument:

```text
--spring.profiles.active=local
```

You do not need to set `KUBECONFIG`, tokens, namespaces, or `KUBERNETES_SERVICE_HOST`. `local` is a runtime Spring profile; `mvn -Plocal` is a Maven build profile and does not automatically mean the same thing unless your project explicitly wires them together.

Watch startup logs to verify that the `local` profile is active. Do not allow `k8s` to also be activated via includes, groups, or IDE settings. The two adapters in the example intentionally exclude one another via profile expressions.

If you activate `local,k8s` simultaneously, neither adapter matches and the application fails to create `CatalogGateway`. That catches conflicting configuration at the bean layer rather than preventing `application-k8s.yml` imports; config loading may already have occurred earlier. Therefore, pick the right profile right at startup.

## 8. Calling the API and Observing Business Behavior

Once the application starts, open another terminal:

```powershell
Invoke-RestMethod 'http://127.0.0.1:8080/actuator/health'

Invoke-RestMethod 'http://127.0.0.1:8080/quotes/spring-book?quantity=2' |
    ConvertTo-Json
```

Illustrative quote output:

```json
{
  "sku": "spring-book",
  "quantity": 2,
  "unitPrice": 120000.00,
  "total": 240000.00,
  "message": "Test data in local JVM"
}
```

Decimal formatting may differ slightly across JSON tools; the monetary values and calculation results must be equivalent.

Test further:

| Request | Expected result |
| --- | --- |
| `GET /quotes/kubernetes-book?quantity=3` | HTTP 200, total 540000.00 |
| `GET /quotes/not-found?quantity=1` | HTTP 404 |
| `GET /quotes/spring-book?quantity=0` | HTTP 400 |
| `GET /quotes/spring-book?quantity=abc` | HTTP 400 because `quantity` cannot be parsed as an integer |
| `GET /actuator/health` | HTTP 200 when sample app components are healthy |

The 400/404 responses are business/HTTP protocol validation outcomes, not signs that Kubernetes needs to be turned back on.

In a real application, if there is a datasource, message broker, or other service, those can still affect health. Disabling Kubernetes health does not make those dependencies disappear. The `local` profile needs corresponding choices for every dependency the practice flow actually uses.

## 9. Proving Local Needs No Cluster

Starting successfully on a machine that already has a `kubeconfig` is not enough to prove independence. Code might still quietly use existing credentials.

Verify across the following layers:

### Requires No Kubernetes Configuration to Run

Launch using the `local` profile in an environment where no namespace, token, or `kubeconfig` path is provided to the application. The sample application must produce quotes from in-memory data.

If you want to verify `KUBECONFIG` plays no required role, you can point it to a nonexistent path in a **dedicated test terminal**:

```powershell
$previousKubeconfig = $env:KUBECONFIG

try {
    $missingKubeconfigName =
        'local-profile-' + [guid]::NewGuid().ToString('N') + '.yaml'

    $env:KUBECONFIG = Join-Path $env:TEMP $missingKubeconfigName

    if (Test-Path -LiteralPath $env:KUBECONFIG) {
        throw 'Test path must not exist yet.'
    }

    .\mvnw.cmd '-Dspring-boot.run.profiles=local' spring-boot:run
} finally {
    if ($null -eq $previousKubeconfig) {
        Remove-Item Env:KUBECONFIG -ErrorAction SilentlyContinue
    } else {
        $env:KUBECONFIG = $previousKubeconfig
    }
}
```

This snippet neither creates nor deletes any `kubeconfig` file. After stopping the application with Ctrl+C, the `finally` block restores the previous environment variable.

This is only an extra check. It does not strictly prove zero cluster access: a client could still pick up credential overrides, default files, or other sources if integration code were still active.

### Running When the API Is Unreachable

For stronger verification, run the artifact with prepared dependencies in an environment with no `kubeconfig`/`ServiceAccount` and no network path to the Kubernetes API, such as an isolated CI environment. Under the `local` profile:

- The application still starts.
- Quote requests still return accurate results.
- There are no list/watch loops, reconnects, or discovery cache waits.
- No `port-forward` session is needed for requests to complete.

Network isolation must apply to the exact environment running the JVM. Changing Windows network settings does not necessarily reflect the connectivity of a JVM running in WSL, a container, or a remote host.

### Cross-Checking Beans and Runtime Activity

You can run with `--debug` to read the auto-configuration conditions evaluation report. Look for Kubernetes configurations that were not activated due to the chosen properties or platform.

The condition report is supporting evidence, not coverage for manually constructed clients. In projects with custom integration code, separately inspect client creation sites, constructors, `ApplicationRunner` beans, scheduled tasks, and health contributors. If your environment has network monitoring, also confirm no requests are sent to the API server.

You cannot conclude "Kubernetes-independent" merely from fewer log errors or `/actuator/health` turning `UP`.

## 10. Fixes That Create an Illusion of Independence

### Merely Changing the Import to Optional

Configuration:

```yaml
spring:
  config:
    import: "optional:kubernetes:"
```

still declares a Kubernetes source. `optional:` does not mean disabling the resolver, disabling the client, or guaranteeing zero network requests; error handling also depends on location type and implementation. If your goal is independent local execution, do not load documents containing Kubernetes imports on that execution path.

Similarly, `fail-fast=false` changes how the app reacts to config-loading errors; it is not a switch that removes the dependency.

### Merely Setting an Empty Import in application-local.yml

Do not rely on overriding:

```yaml
spring:
  config:
    import: ""
```

to undo the effect of an import already discovered in another config document. Put the Kubernetes import directly inside the properly profile-conditioned document instead of making `local` "strip" imports from the shared file.

If you prefer a single multi-document YAML file, you can replace the separate profile files with this structure:

```yaml
spring:
  application:
    name: checkout-service

---
spring:
  config:
    activate:
      on-profile: local
  main:
    cloud-platform: NONE
  cloud:
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: false

---
spring:
  config:
    activate:
      on-profile: k8s
    import: "kubernetes:"
  main:
    cloud-platform: KUBERNETES
```

This snippet illustrates conditional placement and does not include every setting from the sample app. Pick either multi-file or multi-document consistently rather than maintaining two full config sets that override one another unpredictably.

### Disabling Discovery While Code Still Requires Injecting DiscoveryClient

The following example tightly couples the business layer to discovery:

```java
// Design example to reconsider for the local execution path.
public PricingService(DiscoveryClient discoveryClient) {
    // ...
}
```

When discovery is disabled, the bean may not exist. The fix is to introduce an appropriate business abstraction and adapters like `CatalogGateway` above, or only create configurations requiring discovery under the integration profile.

Do not create a fake, overly privileged Kubernetes client just to satisfy a constructor. Nor should you catch every error and return a success result, because that destroys the ability to tell a broken environment apart from valid data.

### Using a Load-Balanced Client with a localhost URL

If you choose a local variant that calls an HTTP stub at `http://127.0.0.1:18080`, use a plain HTTP client. A `@LoadBalanced` client may interpret the host as a service ID and look up instances instead of calling that address directly.

In that variant, the `local` profile still needs no Kubernetes, but it does require the local stub to be running. Document that requirement clearly; do not describe it as the purely in-memory adapter from the main lesson.

### Disabling Only the Health Indicator

`management.health.kubernetes.enabled=false` disables only that health contributor. It does not guarantee Config Data skips API calls, disable custom informers, or disable Kubernetes calls inside an `ApplicationRunner`.

If health turns green while the application still requires a `kubeconfig` to start, the `local` profile has not met its goal.

## 11. Controlling Configuration from the Runtime Environment

`application-local.yml` is just one configuration source. Environment variables, system properties, run arguments, and external config files can produce results different from what you expected.

When `local` unexpectedly calls Kubernetes, inspect these sources:

| Source | Values to look for |
| --- | --- |
| Program arguments in IDE or `java` command | `--spring.profiles.active`, `--spring.config.import`, `--spring.main.cloud-platform` |
| Environment variables | `SPRING_PROFILES_ACTIVE`, `SPRING_PROFILES_INCLUDE`, `SPRING_CONFIG_IMPORT` |
| External config files | `application.yml`, `application-local.yml` in the working directory or extra locations |
| Custom config locations | `SPRING_CONFIG_LOCATION`, `SPRING_CONFIG_ADDITIONAL_LOCATION` |
| JSON and JVM configs | `SPRING_APPLICATION_JSON`, VM options, `JAVA_TOOL_OPTIONS` |
| Indirect profile activation | `spring.profiles.include`, profile groups, or code calling `setAdditionalProfiles` |
| Legacy project bootstrap | `spring-cloud-starter-bootstrap`, `spring.cloud.bootstrap.enabled`, bootstrap config loading Kubernetes |

Inspect only the needed values; do not dump the full environment or configs containing credentials into logs.

`spring.profiles.active` must not be placed inside `application-local.yml` for the file to activate itself. Likewise, review profile includes/groups in shared configuration because they can add profiles beyond what you passed at launch. These rules are in [Spring Boot Profiles](https://docs.spring.io/spring-boot/3.5/reference/features/profiles.html).

For projects using legacy bootstrap, a flag inside `application-local.yml` may not be processed early enough to control bootstrap sources. Separate bootstrap configuration per environment or intentionally migrate to Config Data. The main example in this lesson does not enable bootstrap.

Do not fix issues by excluding lists of auto-configuration class names copied from another release. First compare imports, profiles, feature flags, and custom beans; auto-configuration names and structure can change across releases.

## 12. Keeping Clear Boundaries Between Local and Kubernetes Testing

The `local` profile helps test one set of behaviors without replacing all integration tests:

| Feature | In this lesson's local profile | Must be verified in integration environment |
| --- | --- | --- |
| `DiscoveryClient` | Disabled; local adapter uses no service ID | Namespace, Service/EndpointSlice, instance filtering, RBAC list/watch |
| ConfigMap | Values live in local file | Name/namespace, read permissions, precedence, and loaded data |
| Secret | Not read from API; no real credentials used | Secret source, access permissions, and injection into app |
| Spring Cloud LoadBalancer | Not needed for in-memory adapter | Instance selection, ports, and network path to instances |
| Configuration Watcher | Not deployed; edit file and restart JVM | Resource watching, event dispatch, refresh, and connectivity to app |
| Pod Health Indicator | Disabled because local JVM does not represent a Pod | Pod metadata, readiness/liveness, and real operational conditions |
| Quote calculation rules | Testable with fixed sample data | Further testing against real contracts and live system data |

If a real application uses a database or message queue, you can choose an in-memory adapter, a local process, or a dedicated container for that feature. Explicitly state which parts still require infrastructure; naming a profile `local` does not make every dependency vanish on its own.

Changing `demo.message` in the local config file requires restarting the JVM in this lesson's flow. Kubernetes Configuration Watcher does not watch source files on your laptop and does not participate in local runs.

## 13. Troubleshooting Common Errors

| Symptom | Most likely cause to check first | Remediation |
| --- | --- | --- |
| Local asks for namespace or `kubeconfig` at startup | Kubernetes import or integration beans are still loading | Separate config documents and beans into the right profile |
| Requests made to `kubernetes.default.svc` | Auto-configuration or custom client is still active | Check `cloud-platform`, feature flags, and client creation sites |
| Hangs on discovery cache initialization message | Discovery not disabled or `k8s` profile pulled in | Check active profiles, includes/groups, and external config |
| Cannot create `DiscoveryClient` | Business bean still strictly requires discovery | Extract an adapter or instantiate that bean only in discovery profiles |
| Cannot create `CatalogGateway` in example | Neither `local`/`k8s` selected, or both selected | Fix launch profile; do not add a sample-data fallback across all environments |
| `demo.message` not found | Local file not loaded or config location changed | Check active profile and `spring.config.location` |
| Local returns `503 No instances available` | Using a service ID with a load-balanced client | Use the local adapter or a plain HTTP client with a stub URL |
| Health stays `DOWN` | Another contributor like datasource/broker is down | Inspect the failing component and corresponding dependency config |
| Works in terminal, fails in IDE | Run Configuration differs in profile, env vars, or working dir | Align run config and check external files being loaded |
| Message edited, but response unchanged | JVM still uses configuration loaded at startup | Stop and restart, or design explicit refresh if truly needed |

Never fix local failures by granting `cluster-admin`, disabling TLS verification, or requiring every developer to carry cluster credentials. Those changes do not fix a local execution path that accidentally depends on infrastructure.

## 14. Hands-On Exercise and Completion Criteria

Execute on the sample application:

1. Create the three configuration files according to their roles: shared, `local`, and `k8s`.
2. Add the gateway and in-memory adapter, then run with the `local` profile.
3. Call the quote endpoint for both sample products; also verify invalid quantity and non-existent product cases.
4. Rerun without providing any Kubernetes configuration, then verify in an environment with no API access.
5. Change `demo.message` in the local file, restart, and observe the response.
6. Try omitting the profile or enabling both `local` and `k8s` to see that misconfiguration is not masked by the sample adapter. Only test enabling `k8s` in a suitable test environment, as that profile's import can be processed early.
7. Stop the JVM; restore test environment variables if modified.

Use this table to self-assess:

| Criterion | Required evidence |
| --- | --- |
| `local` explicitly selected | Startup logs show the right profile; `k8s` profile is not pulled in |
| No cluster configuration loaded | No Kubernetes import in the config document selected for `local` |
| Business logic works | Quotes and HTTP status codes match the lesson's data and inputs |
| No credentials or API needed | Flow succeeds without credentials and without access to the Kubernetes API |
| Beans properly separated | `local` uses the in-memory adapter; `k8s` adapter is not created |
| Understand test scope | Can distinguish local business testing from cluster RBAC, discovery, Pod, and refresh testing |

A clean local run lets you edit and test business logic directly on your machine while keeping integration points isolated for dedicated testing on Kubernetes. Each Spring Cloud Kubernetes feature is enabled only where the actual need and operational prerequisites exist.
