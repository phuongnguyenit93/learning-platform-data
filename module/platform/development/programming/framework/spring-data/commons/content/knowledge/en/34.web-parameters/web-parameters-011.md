# Distinguishing Web Support from Exporting Repositories as REST APIs

An application can accept `Pageable` in a controller, convert a URL ID into a domain object, and build pagination links without automatically exporting repositories as REST APIs. Those capabilities belong to Spring Data Commons's web integration. Creating repository-backed HTTP resources is the responsibility of a separate module: Spring Data REST.

This lesson belongs to the **Web Parameters** chapter of the **SPRING_DATA_COMMONS** module. The goal is to properly draw boundaries between data abstractions, HTTP handling infrastructure, and API contracts. Making this distinction helps use repositories, CRUD, derived queries, pagination, projections, and metadata according to each store's capabilities while deliberately choosing which operations appear over HTTP.

## 1. Three Layers of Responsibility to Separate

Consider three questions:

1. How does Java invoke an operation to save or find data?
2. How does a controller receive pagination information from a request?
3. Who decides which endpoints exist, which HTTP methods they accept, and how resources are returned?

The three questions correspond to different responsibilities:

| Component | Primary responsibility | Examples |
| --- | --- | --- |
| Repository and store module | Provides and executes data access contracts | `findById`, `save`, queries by method name |
| Spring Data Web Support | Integrates Spring Data types into the web layer | Converts query parameters into `Pageable`, `Sort` |
| HTTP resource layer | Defines paths, operations, and API representations | Hand-written controllers or Spring Data REST exporters |

`CrudRepository` defines data operations in Java. Its contract does not automatically declare a URL, a controller, or an HTTP status code; see the [CrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html).

For example, a repository having `deleteById` is not enough to infer that the application already has `DELETE /customers/{id}`. There must be a web-layer mechanism mapping HTTP to that data operation.

## 2. How Does Spring Data Web Support Assist Controllers?

### 2.1. Receiving Pageable and Sort from Requests

A hand-written controller can declare:

```java
@GetMapping("/api/customers")
CustomerPage list(Pageable pageable) {
    return queries.findCustomers(pageable);
}
```

Here, `CustomerPage` and `queries` are a response type and service defined by the application. Once appropriate web infrastructure is registered, a request like the following can be converted into Java parameters:

```http
GET /api/customers?page=0&size=15&sort=name,asc
```

Web support understands pagination and sorting info. The `/api/customers` path is still created by `@GetMapping`. If you delete the controller and have no other resource-exporting mechanism, the resolver's continued presence does not keep this endpoint alive.

In a Spring MVC application that already has MVC configuration, you can enable the integration with:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

@Configuration
@EnableSpringDataWebSupport
class DataWebConfiguration {
}
```

The application may already have corresponding auto-configuration; use one consistent configuration mechanism. The snippet above is not a complete configuration for the entire application, store, and data connection.

### 2.2. DomainClassConverter Supports Finding Domain Objects

When eligible, you can use a domain type in the handler signature:

```java
@GetMapping("/api/customers/{id}/summary")
CustomerView summary(@PathVariable("id") Customer customer) {
    return new CustomerView(customer.getId(), customer.getName());
}
```

The example assumes `Customer` is a mapped domain class with appropriate getters and a repository eligible for the converter. Spring converts the ID string to the domain's ID type and looks it up through the repository. Commons documentation states the repository must implement `CrudRepository` to be discovered for this conversion mechanism. Web support components, including the converter and resolvers, are described in [Spring Data Commons Web Support](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html).

The converter does not create the `/api/customers/{id}/summary` mapping; the annotation on the handler creates that mapping. Nor does it decide whether the caller is allowed to read the customer that was just found.

Choosing the converter requires accounting for the lookup happening during parameter resolution, before the handler body. If access rules require querying by both ID and tenant or owner, accepting the ID and calling a service with an explicitly scoped query usually expresses the policy more clearly.

### 2.3. Producing Representations and Links Does Not Mean Exporting Repositories

Web integration can support certain serialization types and work alongside Spring HATEOAS when appropriate dependencies are present. Controllers can also manually return DTOs, pagination models, or models with links.

A response containing `_links` or a type named `PagedModel` does not prove the endpoint was generated by Spring Data REST. Hand-written controllers can build those representations as well.

## 3. Hand-Written Controllers Can Still Use Commons Abstractions Fully

The following example assumes Java 17 or later, Spring MVC, and Spring Data Commons with [org.springframework.data.web.PagedModel](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedModel.html) (3.3 or later). The application has registered web support and has an implementation of `CustomerQueries`.

```java
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedModel;
import org.springframework.data.web.PageableDefault;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/customers")
class CustomerController {

    private final CustomerQueries queries;

    CustomerController(CustomerQueries queries) {
        this.queries = queries;
    }

    @GetMapping
    PagedModel<CustomerView> list(
            @PageableDefault(size = 15, sort = "id")
            Pageable pageable) {

        return new PagedModel<>(queries.findVisible(pageable));
    }

    @GetMapping("/{id}")
    CustomerView detail(@PathVariable("id") Long id) {
        return queries.findVisibleById(id)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Customer not found"));
    }
}

interface CustomerQueries {
    Page<CustomerView> findVisible(Pageable pageable);

    Optional<CustomerView> findVisibleById(Long id);
}

record CustomerView(Long id, String name) {
}
```

`CustomerQueries` is the application's query port, not an interface for which Spring automatically generates an implementation just because it has those two methods. Its implementation needs to call an appropriate repository or query mechanism.

The name `findVisible` expresses the intent that data scope must be enforced inside the implementation. This example does not contain implementations for authorization, tenancy, or sort validation; the application must add those policies.

In this flow:

```text
HTTP request
    -> Application-written CustomerController
    -> Application-implemented CustomerQueries
    -> Store repository/query
    -> Data
```

The repository can use derived queries, Query by Example, or projections if the store supports them. The controller still decides URLs, DTOs, and HTTP errors itself.

Even if the internal repository has `save` or `deleteById`, the controller above only declares two read handlers. Write operations do not automatically gain corresponding URLs by enabling web support.

## 4. Spring Data REST Builds an HTTP Resource Layer from Repositories

Spring Data REST is a separate module providing infrastructure to export resources based on eligible repositories. In a Spring Boot application, the starter commonly used for this purpose is:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-rest</artifactId>
</dependency>
```

This is an illustrative dependency snippet, assuming the project already has compatible dependency management. It does not replace store dependencies, drivers, or repository configuration.

With Spring Boot and suitable auto-configuration conditions, adding the starter can activate Spring Data REST. With manually configured MVC, you must integrate the corresponding REST configuration. Getting started is explained in [Getting started with Spring Data REST](https://docs.spring.io/spring-data/rest/reference/introduction/getting-started.html).

### 4.1. Example of an Exported Repository Resource

This example is a **separate option** from the controller approach in the previous section. Assume the `Customer` domain has properties `id` and `name`, mapped for a store supporting the declared queries.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;
import org.springframework.data.repository.query.Param;
import org.springframework.data.rest.core.annotation.RepositoryRestResource;
import org.springframework.data.rest.core.annotation.RestResource;

@RepositoryRestResource(
        path = "customers",
        collectionResourceRel = "customers")
public interface CustomerRepository
        extends CrudRepository<Customer, Long>,
                PagingAndSortingRepository<Customer, Long> {

    @RestResource(path = "by-name", rel = "by-name")
    Page<Customer> findByName(
            @Param("name") String name,
            Pageable pageable);
}
```

Both CRUD and pagination are explicitly declared to show the two capabilities used. Do not assume every repository interface across all Spring Data generations shares the same inheritance tree.

When Spring Data REST is enabled, the repository is selected for export, and no other exposure policy blocks operations, paths may include:

```http
GET /data/customers
GET /data/customers/42
GET /data/customers/search/by-name?name=Lan&page=0&size=10
```

The `/data` prefix is configured in the next section; it does not come from the `path = "customers"` annotation.

### 4.2. HTTP Methods Depend on Repository Operations and Exposure Policies

With appropriate configuration, collection resources can support listing or creating; item resources can support reading, updating, or deleting. Spring Data REST selects repository operations to execute HTTP operations.

This does not mean every Java method always becomes its own URL. CRUD operations are mapped according to exporter rules; query methods have their own search resource mechanism. Resources, backing methods, and HAL representations are described in [Repository resources](https://docs.spring.io/spring-data/rest/reference/repository-resources.html).

For instance, a read-only repository does not automatically gain write capability. Conversely, adding an internal method can affect the HTTP surface if export rules permit it. Therefore, treat the repository and export policy as joint inputs determining the API.

## 5. Annotations of the Two Mechanisms Do Not Substitute for Each Other

| Component | Where does it live? | Meaning in the right context |
| --- | --- | --- |
| `@EnableSpringDataWebSupport` | Application configuration | Registers Commons web integration |
| `@GetMapping`, `@PostMapping` | Handler in a controller | Declares HTTP mappings written by the application |
| `@PageableDefault` | `Pageable` parameter | Chooses defaults during parameter resolution |
| `@RepositoryRestResource` | Repository | Customizes Spring Data REST resource export metadata |
| `@RestResource` | Repository/query method or supported element | Customizes metadata/exposure in Spring Data REST |
| `@RestController` | Controller class | Marks a controller returning data via response body |

Easily mistaken inferences:

- Having `@EnableSpringDataWebSupport` means every repository will get endpoints: that annotation does not perform that job.
- A repository lacking `@RepositoryRestResource` is definitely not exported: this depends on Spring Data REST's detection strategy.
- Having `@RepositoryRestResource` means only Commons is needed: the annotation requires active Spring Data REST infrastructure to participate in exporting.
- Having `@RestController` means repositories are mapped automatically: the controller still needs its mappings and data-calling logic.

Spring Data REST builds on Spring Data abstractions and can use related web infrastructure. That shared usage does not turn the two mechanisms into a single configuration switch.

## 6. Actively Choosing Which Repositories Are Exported

### 6.1. Configuring Export by Annotation

You can restrict repository discovery to a strategy that selects only appropriately annotated repositories:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.rest.core.config.RepositoryRestConfiguration;
import org.springframework.data.rest.core.mapping.RepositoryDetectionStrategy
        .RepositoryDetectionStrategies;
import org.springframework.data.rest.webmvc.config.RepositoryRestConfigurer;
import org.springframework.web.servlet.config.annotation.CorsRegistry;

@Configuration
class RepositoryApiConfiguration implements RepositoryRestConfigurer {

    @Override
    public void configureRepositoryRestConfiguration(
            RepositoryRestConfiguration config,
            CorsRegistry cors) {

        config.setBasePath("/data");
        config.setRepositoryDetectionStrategy(
                RepositoryDetectionStrategies.ANNOTATED);
    }
}
```

The configuration above assumes Spring Data REST is initialized and the configuration class is detected. `ANNOTATED` is a repository-level opt-in strategy. It does not mean every method of a selected repository must also have its own opt-in annotation.

Spring Data REST's default policy may select public repositories without explicit export annotations. `DEFAULT`, `ANNOTATED`, and other strategies are described in [Customizing repository exposure](https://docs.spring.io/spring-data/rest/reference/customizing-sdr.html).

### 6.2. Not Exporting a Repository or Query Method

Example for an internal repository:

```java
@RepositoryRestResource(exported = false)
public interface InternalCustomerRepository
        extends CrudRepository<Customer, Long> {
}
```

Or disabling export for a single query method only:

```java
@RestResource(exported = false)
Page<Customer> findByName(
        @Param("name") String name,
        Pageable pageable);
```

Effectiveness must be evaluated alongside the actual detection/exposure strategy. Do not choose a strategy that ignores annotations and assume `exported = false` remains an absolute barrier.

These annotations control Spring Data REST's exporter. They do not forbid an internal service from calling the repository, nor do they disable a hand-written controller using the same repository.

### 6.3. Repository Opt-In Differs from Method Opt-In

If you want to disable default exposure at both repository and method levels, Spring Data REST provides:

```java
config.disableDefaultExposure();
```

When using this approach, repositories and methods must be marked appropriately to create the desired resources. Simply placing `@RepositoryRestResource` and expecting all CRUD methods to appear may not satisfy this configuration. See the definition of [disableDefaultExposure in RepositoryRestConfiguration](https://docs.spring.io/spring-data/rest/docs/current/api/org/springframework/data/rest/core/config/RepositoryRestConfiguration.html).

Disabling a single `delete` method should also not be interpreted as covering every deletion variant or every HTTP operation. Inspect CRUD signatures, method selection rules, and resource exposure in the version you use.

## 7. Resource Export Does Not Replace Business Design

### 7.1. The Service Layer Does Not Automatically Become a Mandatory Path

Compare the two flows:

```text
Hand-written controller:
HTTP -> Controller -> Application service -> Repository

Resource exported by Spring Data REST:
HTTP -> Spring Data REST infrastructure -> Repository
```

The second flow does not automatically insert a business service just because that service also exists in the application context.

Suppose canceling an order must verify state, issue a refund, and record history. A business endpoint `POST /orders/{id}/cancel` can express that use case via an application service. Allowing deletion of an order record through CRUD does not automatically carry the same semantics.

Spring Data REST provides extension points and integrations, but the application must design them intentionally. Do not infer a multi-step business workflow from the name of a CRUD operation.

### 7.2. Exposure Differs from Authorization

"Does the resource exist?" and "Is this caller allowed to perform the operation?" are two different questions.

`exported = false` can exclude an operation from the exporter under the right policy. It is not a per-user authorization system. Conversely, an exported resource still needs authentication and access control suited to the application.

Spring Data REST integrates with Spring Security, including method-level checks when enabled and configured properly; see [Spring Data REST Security](https://docs.spring.io/spring-data/rest/reference/security.html). Other call paths to the same data must also follow their policies.

### 7.3. Projections, Auditing, and Metadata Still Have Their Own Scope

Projections help choose data representations according to repository capabilities and supported API mechanisms. They do not implicitly enforce per-object read permissions or restrict writable fields.

Auditing helps manage metadata such as creator or modification time when the store and configuration meet requirements. Enabling web support or exporting repositories does not automatically complete auditing setup.

Query by Example also does not automatically become an open search API over every property. If you want clients to send filter conditions, you need an input contract and an appropriate translation mechanism; with hand-written endpoints, the application implements that in controllers/services. With Spring Data REST, check the exact resource/query mechanisms supported by the exporter.

## 8. Same Pageable, Yet HTTP Configuration May Differ

Both hand-written controllers and Spring Data REST collection resources can work with pagination. Two endpoints both accepting `page`, `size`, and `sort` do not prove they share the same processing path or identical overall configuration.

For example:

| Decision | Hand-written controller | Spring Data REST |
| --- | --- | --- |
| Base path | `@RequestMapping` or related MVC config | Base path configuration and resource metadata |
| Handler defaults | Can use `@PageableDefault` | Follows exporter configuration/infrastructure |
| Response type | DTO or model chosen by controller | Resource representation per REST configuration |
| Allowed sort list | Application validates before querying | Needs policy aligned with resources and queries |
| Data scope | Service/query chosen by application | Repository, queries, and configured controls |

Do not change resolver settings for controllers and assume every REST endpoint received the same policy. Conversely, changing Spring Data REST's base path does not automatically alter `@RequestMapping("/api/customers")` in a standard controller.

## 9. Choosing the Approach That Fits the API Contract

A hand-written controller is usually convenient when URLs, DTOs, error codes, and operations must closely follow use cases: approving requests, issuing refunds, aggregating reports, or querying across multiple data sources. Web support reduces parameter conversion boilerplate while letting the application own the contract.

Spring Data REST fits when you deliberately choose a repository-backed resource model and want to leverage the module's export, linking, pagination, and customization infrastructure. That choice still requires designing export scope and access behavior.

Both approaches can coexist if boundaries are clear. For instance, `/data/customers` serves exported resources while `/api/customer-onboarding` serves a dedicated use case. Avoid letting the two areas overlap in mappings or mutate the same data under conflicting business policies.

A sound decision rests on the desired contract and store capabilities, not merely on the existence of a repository interface.

## 10. Identifying Behavior Through a Controlled Experiment

You can envision two independent configurations:

| Situation | Expected observation |
| --- | --- |
| Repository and web support present, no controller or exporter | Those components do not create CRUD endpoints on their own |
| Add controller with `@GetMapping` | The mapping declared by the controller exists |
| Controller accepts `Pageable` | Resolver converts parameters when configured properly |
| Add Spring Data REST and repository selected for export | Resources appear per exporter rules |
| Disable repository export under matching policy | Corresponding exporter resources are no longer exported |
| Still keep a separate controller calling that repository | The controller's mappings must be inspected independently |

When observing a real application, a standalone `401`, `403`, or `404` response is not enough to determine whether a repository is exported: security filters, base path, and other mappings can affect the outcome. Cross-check export configuration, the handler serving the request, and the repository method invoked.
