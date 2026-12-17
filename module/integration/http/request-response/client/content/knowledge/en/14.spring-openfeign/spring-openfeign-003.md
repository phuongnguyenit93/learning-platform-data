# Mapping HTTP Methods, Paths, Parameters, Headers, and Bodies with Spring MVC Contract

**Spring Cloud OpenFeign** allows describing an HTTP client using a **Java interface** and familiar Spring MVC annotations. Instead of manually building `HttpRequest`, setting URIs, passing headers, and decoding responses at every call site, the application defines the contract through `@FeignClient`, `@GetMapping`, `@PostMapping`, `@PathVariable`, `@RequestParam`, `@RequestHeader`, and `@RequestBody`. Spring Cloud OpenFeign uses **SpringMvcContract** to translate those annotations into request metadata for Feign.

This lesson belongs to the **Spring Cloud OpenFeign** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. The focus is on **accurately mapping a Java method to an HTTP request**: the right HTTP verb, URI, query parameters, headers, body, and data format. That forms the foundation for applying reliability policies such as timeouts, authentication, retries, connection management, observability, and abnormal network testing.

> **Version scope:** Examples describe modern Spring Cloud OpenFeign using the default Spring MVC contract. Exact configuration depends on the selected Spring Boot, Spring Cloud release train, and HTTP transport. Examples use Java 17+ where `record` appears. Do not copy configurations from a different release train without checking compatibility.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `SpringMvcContract` in the Feign execution pipeline.
2. Create a Feign interface with `@FeignClient` and set the base URL or service name accurately.
3. Map GET, POST, PUT, PATCH, and DELETE using their corresponding annotations.
4. Distinguish path variables, query parameters, and request headers, including optional values and lists.
5. Send JSON bodies with `@RequestBody` and specify `consumes`/`produces` accurately.
6. Use `@SpringQueryMap`, `@CollectionFormat`, and `@RequestPart` in appropriate scenarios.
7. Classify errors caused by contract mismatches, HTTP statuses, network failures, and decoding failures.
8. Write tests verifying the actual outgoing wire request rather than merely checking the Java interface.

## 2. How Does SpringMvcContract Turn Annotations into Requests?

A Feign client has two parts:

- **Declarative part:** an interface with Spring MVC annotations describing the HTTP endpoints.
- **Execution part:** a proxy created by Spring Cloud OpenFeign using `Contract`, `Encoder`, `Decoder`, `Client`, and other configured components.

~~~text
@FeignClient(name, url, path)
        |
        v
Java interface + method annotations
        |
        v
SpringMvcContract
  - HTTP method (GET/POST/...)
  - path template
  - path/query/header variables
  - consumes / produces
  - body parameter
        |
        v
Feign method metadata + request template
        |
        v
Apply arguments on method invocation, encode body/parameters
        |
        v
RequestInterceptor / HTTP Client transport
        |
        v
Server -> HTTP response -> Decoder or ErrorDecoder
        |
        v
Return value or exception to caller
~~~

**`SpringMvcContract` is not a Spring MVC server runtime.** It reads annotations on a **client interface** to build **outbound** requests; it does not register inbound routes, turn the interface into a controller, or automatically provide server-specific features such as `@AuthenticationPrincipal` argument resolution or server-side business validation.

Spring Cloud OpenFeign provides `SpringMvcContract` by default along with `SpringEncoder` and `SpringDecoder` (typically wrapped in `ResponseEntityDecoder`). If you replace the contract with `feign.Contract.Default`, annotations such as `@GetMapping`/`@RequestParam` will no longer be interpreted as a Spring MVC contract. Do not arbitrarily mix native Feign annotations like `@RequestLine`/`@Param` with the Spring MVC contract.

### Five Components to Distinguish

| HTTP Component | Where Declared? | Example |
| --- | --- | --- |
| Method | `@GetMapping`, `@PostMapping`, `@RequestMapping(method = ...)` | `GET /products/42` |
| Path | `@FeignClient(path = ...)` and `@GetMapping("/products/{id}")` | `/api/v1/products/42` |
| Query | `@RequestParam`, `@SpringQueryMap`, `params` attribute | `?locale=vi&page=0` |
| Header | `@RequestHeader`, `headers` attribute, `consumes`/`produces` | `Accept: application/json` |
| Body | `@RequestBody`, `@RequestPart`, and encoder | JSON or multipart |

These are five distinct channels. An ID placed in the path does not become a query parameter; `Accept` does not replace `Content-Type`; and a DTO does not turn into JSON merely by having `@PostMapping` if the encoder or media type is missing or mismatched.

## 3. Initializing Spring Cloud OpenFeign with the Right Scope

In a Spring Boot application, add the dependency:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-openfeign</artifactId>
</dependency>
~~~

The snippet shows only the starter. The Spring Cloud version should be managed by a BOM/release train **compatible with the project's Spring Boot version**, without attaching an arbitrary version number directly to the dependency.

Enable scanning for Feign clients in application configuration:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(clients = CatalogFeignClient.class)
public class IntegrationApplication {
    public static void main(String[] args) {
        SpringApplication.run(IntegrationApplication.class, args);
    }
}
~~~

`@EnableFeignClients(clients = ...)` lists the exact clients to register. In multi-module projects, `basePackages` can also be used to scan client packages; never assume an interface in another module will be discovered automatically.

### How Do name, url, and path Differ?

~~~java
import org.springframework.cloud.openfeign.FeignClient;

@FeignClient(
        name = "catalog-api",
        url = "${integration.catalog.base-url}",
        path = "/api/v1")
public interface CatalogFeignClient {
    // Endpoints declared at method level.
}
~~~

~~~yaml
integration:
  catalog:
    base-url: https://catalog.example.com
~~~

In this example:

- **name = "catalog-api"**: identifies the named Feign client for client-specific configuration and bean creation. `name` remains a required attribute in modern OpenFeign configuration even when `url` is supplied.
- **url**: externally configured target address; here it points directly to a fixed endpoint instead of discovering instances by service name.
- **path = "/api/v1"**: path prefix applied to methods in this interface.
- **@GetMapping("/products/{id}")** on a method yields `/api/v1/products/{id}` before variable substitution.

If a fixed URL is **not** declared, `name` can be used for service resolution via Spring Cloud LoadBalancer/service discovery when those components are present. Do not assume that adding `@FeignClient(name = ...)` alone provides discovery and load balancing: that depends on dependencies and the deployment environment.

**Important note:** Do not place `@RequestMapping` at the **class/interface level** of a `@FeignClient` interface to declare a base path. That pattern is **no longer supported** in modern Spring Cloud OpenFeign. Use `path` on `@FeignClient` and `@GetMapping`/`@PostMapping` on each method.

## 4. Complete Example: A Feign Interface for Catalog API

Here is a Java 17+ example combining methods, paths, queries, headers, and a JSON body in one interface:

~~~java
import java.util.List;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;

@FeignClient(
        name = "catalog-api",
        url = "${integration.catalog.base-url}",
        path = "/api/v1")
public interface CatalogFeignClient {

    @GetMapping(
            value = "/products/{id}",
            produces = MediaType.APPLICATION_JSON_VALUE)
    ProductDto getById(
            @PathVariable("id") long id,
            @RequestHeader("X-Request-ID") String requestId);

    @GetMapping(
            value = "/products",
            produces = MediaType.APPLICATION_JSON_VALUE)
    List<ProductDto> search(
            @RequestParam("q") String keyword,
            @RequestParam(value = "category", required = false)
            String category,
            @RequestParam("page") int page);

    @PostMapping(
            value = "/products",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    ProductDto create(
            @RequestBody CreateProductRequest body,
            @RequestHeader("Idempotency-Key") String idempotencyKey);

    @PutMapping(
            value = "/products/{id}",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    ProductDto replace(
            @PathVariable("id") long id,
            @RequestBody CreateProductRequest body);

    @DeleteMapping("/products/{id}")
    ResponseEntity<Void> delete(@PathVariable("id") long id);

    record ProductDto(long id, String name, String category) {}
    record CreateProductRequest(String name, String category) {}
}
~~~

The `record` types are illustrative DTOs placed inside the interface so the snippet is self-contained. In real projects, extract DTOs into an appropriate package with their own schema and validation. If the application does not use Java 17, replace them with Java classes having constructors/getters compatible with the chosen JSON mapper.

With base URL `https://catalog.example.com`, calls will produce requests of the form:

| Java Call | Expected HTTP Request |
| --- | --- |
| `getById(42, "req-42")` | GET `/api/v1/products/42`, header `X-Request-ID: req-42` |
| `search("usb", "accessories", 0)` | GET `/api/v1/products?q=usb&category=accessories&page=0` |
| `create(dto, "order-123")` | POST `/api/v1/products`, JSON body, header `Idempotency-Key` |
| `replace(42, dto)` | PUT `/api/v1/products/42`, JSON body |
| `delete(42)` | DELETE `/api/v1/products/42`, returns status and headers via `ResponseEntity` |

No network request is sent merely because Spring creates the proxy. HTTP communication occurs when the application **invokes a method** on the Feign client. The interface defines the contract; the transport executes HTTP, the encoder/decoder handle representations, and the caller is responsible for deciding the business meaning of the status.

## 5. Mapping HTTP Methods

Spring MVC provides shortcut annotations for HTTP methods:

| Annotation | HTTP Method | Typical Scenario |
| --- | --- | --- |
| `@GetMapping` | GET | Fetch a representation or query |
| `@PostMapping` | POST | Create a resource, submit a command, or process a form |
| `@PutMapping` | PUT | Replace a representation per API contract |
| `@PatchMapping` | PATCH | Partially update according to a patch format |
| `@DeleteMapping` | DELETE | Delete or deactivate a resource |
| `@RequestMapping(method = RequestMethod.HEAD)` | HEAD | Fetch metadata without a response body |

Full annotation equivalent to the shortcut:

~~~java
@RequestMapping(
        method = RequestMethod.GET,
        value = "/products/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE)
ProductDto get(@PathVariable("id") long id);
~~~

In real code, add imports for `org.springframework.web.bind.annotation.RequestMapping` and `RequestMethod`. `SpringMvcContract` reads `@RequestMapping` attributes including `method`, `value`/`path`, `params`, `headers`, `consumes`, and `produces`.

### PATCH and Transport Requirements

~~~java
@PatchMapping(
        value = "/products/{id}",
        consumes = "application/merge-patch+json")
ProductDto patch(
        @PathVariable("id") long id,
        @RequestBody String mergePatch);
~~~

HTTP PATCH carries partial-update semantics; the media type **application/merge-patch+json** differs from JSON Patch **application/json-patch+json**. The two formats have completely different application rules. When using PATCH, verify that the chosen HTTP transport actually supports that method. For example, some transports based on older Java implementations do not support PATCH as expected; configure Apache HttpClient 5 or a suitable transport if needed.

**The HTTP method alone does not independently determine safe retries.** GET is generally safe/idempotent by HTTP semantics; PUT and DELETE are semantically idempotent when the server honors the contract; POST is typically not idempotent. PATCH may or may not be. Retrying after a network error also depends on side effects, idempotency keys, request body replayability, and total deadlines.

## 6. Mapping Paths with @PathVariable

Path variables substitute placeholders in a URI template:

~~~java
@GetMapping("/warehouses/{warehouseId}/items/{sku}")
StockDto getStock(
        @PathVariable("warehouseId") String warehouseId,
        @PathVariable("sku") String sku);
~~~

Calling `getStock("hcm-01", "KB-42")` produces the expected path `/warehouses/hcm-01/items/KB-42`, prepended with the client's prefix if configured.

### Rules to Remember

1. Names inside `{...}` must match the names in `@PathVariable("...")`. Specify names **explicitly** instead of relying on Java parameter name metadata.
2. A single path segment differs from an **entire path**. Input `a/b` should not be treated as a normal ID if a slash can alter the path structure.
3. Never interpolate user-supplied strings directly into annotation paths or concatenate URIs across multiple layers.
4. Test percent-encoding for spaces, `/`, `?`, `#`, `%`, and Unicode, especially when resource identifiers are allowed to contain special characters.
5. Path variables, query parameters, and bodies serve different roles; putting secrets in paths or queries risks exposing data in logs, gateways, or monitoring.

In particular, Spring Cloud OpenFeign versions have options governing how slashes are encoded. If an API uses slashes as part of an ID, do not guess behavior from annotations; verify the version/configuration and test actual requests. Usually it is safer to choose IDs without slashes or encode them according to a backend-supported convention.

### Base Path: Use @FeignClient(path), Not Class-Level @RequestMapping

~~~java
@FeignClient(name = "inventory", path = "/v2")
public interface InventoryClient {
    @GetMapping("/warehouses/{id}")
    WarehouseDto getWarehouse(@PathVariable("id") String id);
}
~~~

The request path is `/v2/warehouses/{id}`. Here `name` is a service name, so either a configured URL or an established service-discovery/load-balancing setup is needed. Do not add `@RequestMapping("/v2")` on the interface to replace `path`.

## 7. Query Parameters with @RequestParam

Query parameters are used for filtering, pagination, sorting, and query options:

~~~java
@GetMapping("/products")
List<ProductDto> findProducts(
        @RequestParam("category") String category,
        @RequestParam("page") int page,
        @RequestParam("size") int size);
~~~

Call:

~~~java
client.findProducts("accessories", 1, 20);
~~~

Expected request:

~~~http
GET /api/v1/products?category=accessories&page=1&size=20 HTTP/1.1
Host: catalog.example.com
~~~

### Required, Optional, and Absent Values

~~~java
@GetMapping("/products")
List<ProductDto> find(
        @RequestParam("q") String query,
        @RequestParam(value = "category", required = false)
        String category);
~~~

The annotation marks `category` as optional. The caller should still decide clearly how to pass `null` or empty values and test the **actual query string** under the active OpenFeign/encoder version. Do not assume `null`, an empty string, and an omitted parameter are interpreted identically by the server:

- **Missing key:** `/products?q=usb`.
- **Key without value:** `/products?q=usb&category`.
- **Empty string:** `/products?q=usb&category=`.
- **With value:** `/products?q=usb&category=accessories`.

These four requests can carry different meanings depending on the API server. If the server expects defaults, consider applying defaults in the calling layer or specifying them in the API contract rather than relying on client guesswork.

### Dates and Formatted Data Types

~~~java
import java.time.LocalDate;
import org.springframework.format.annotation.DateTimeFormat;

@GetMapping("/reports")
ReportDto getReport(
        @RequestParam("from")
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
        @RequestParam("to")
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to);
~~~

The goal is to serialize dates as `2026-12-11` rather than machine-locale strings. Support for formatting annotations and conversion services depends on the version and configuration; test real requests for dates, enums, decimals, zones, and custom types. For timestamps, clearly distinguish a UTC instant from a local date/time.

### Multi-Value Queries and CollectionFormat

An API may accept repeated keys:

~~~http
GET /products?tag=java&tag=spring HTTP/1.1
~~~

Or a single key with a comma-separated list:

~~~http
GET /products?tag=java,spring HTTP/1.1
~~~

Spring Cloud OpenFeign supports `@CollectionFormat` to control collection serialization:

Because `feign.CollectionFormat` is an enum and `org.springframework.cloud.openfeign.CollectionFormat` is an annotation with the same simple name, import the Spring annotation and use the fully qualified name for the enum:

~~~java
import java.util.List;
import org.springframework.cloud.openfeign.CollectionFormat;

@CollectionFormat(feign.CollectionFormat.CSV)
@GetMapping("/products")
List<ProductDto> findByTags(@RequestParam("tag") List<String> tags);
~~~

With `CSV` format, the client sends `tag=java,spring` instead of the default **EXPLODED** format for multiple values. Match the exact collection style accepted by the server. For values containing commas or special characters, test encoding and decoding to prevent one element from being split into many.

## 8. Multiple Query Fields: @SpringQueryMap

When an endpoint takes many search parameters, declaring every `@RequestParam` in every method becomes verbose and hard to maintain. **@SpringQueryMap** lets you pass an object or `Map` whose properties are converted into a query string.

~~~java
import org.springframework.cloud.openfeign.SpringQueryMap;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping("/products")
List<ProductDto> search(@SpringQueryMap ProductSearchCriteria criteria);
~~~

Example DTO:

~~~java
public final class ProductSearchCriteria {
    private String keyword;
    private String category;
    private Integer page;

    public ProductSearchCriteria(
            String keyword, String category, Integer page) {
        this.keyword = keyword;
        this.category = category;
        this.page = page;
    }

    public String getKeyword() { return keyword; }
    public String getCategory() { return category; }
    public Integer getPage() { return page; }
}
~~~

A call with keyword `usb`, category `accessories`, and page `1` produces `?keyword=usb&category=accessories&page=1`. Query parameter order is typically **not significant**; tests should compare keys and values rather than asserting exact raw string order.

**Important note:** `@SpringQueryMap` is a Spring Cloud OpenFeign annotation, not `@RequestBody`. It is meant for query strings, typically suitable for GET/search operations. Avoid passing an unannotated search filter DTO on a GET because `SpringMvcContract` may fail to classify the parameter as intended and produce an unexpected request body.

If field names, date formats, or lists do not match the API, a custom `QueryMapEncoder` can be written. However, before customizing the encoder across all clients, consider a dedicated DTO matching the external API contract and scope any custom configuration to that specific Feign client.

## 9. Headers with @RequestHeader and the headers Attribute

Headers express request metadata: content types, authentication, tenant, correlation ID, conditional updates, and intermediary directives.

### Dynamic Per-Call Headers

~~~java
@GetMapping("/products/{id}")
ProductDto getProduct(
        @PathVariable("id") long id,
        @RequestHeader("X-Request-ID") String requestId,
        @RequestHeader("X-Tenant-ID") String tenantId);
~~~

Each method invocation supplies the corresponding headers. This is helpful when values belong to a single request or tenant and the caller should make that dependency explicit.

### Static Contract Headers

`@RequestMapping` and its shortcuts support the `headers` attribute:

~~~java
@GetMapping(
        value = "/products",
        headers = "X-Api-Version=2",
        produces = MediaType.APPLICATION_JSON_VALUE)
List<ProductDto> listV2();
~~~

Per `SpringMvcContract`, the `headers` attribute is parsed into request metadata. Use it for fixed headers required by the API contract; if per-session or per-tenant tokens/secrets are needed, prefer dynamic headers or properly scoped interceptors.

### Interceptor for Shared Headers

When every endpoint of a Feign client needs the same header, use a `RequestInterceptor` instead of repeating `@RequestHeader`:

~~~java
import feign.RequestInterceptor;
import org.springframework.context.annotation.Bean;

public class CatalogFeignConfiguration {
    @Bean
    RequestInterceptor clientIdentityHeader() {
        return template ->
                template.header("X-Calling-Service", "integration-api");
    }
}
~~~

~~~java
@FeignClient(
        name = "catalog-api",
        configuration = CatalogFeignConfiguration.class)
public interface CatalogFeignClient {
    // Mapping methods...
}
~~~

`CatalogFeignConfiguration` in the example is client-specific configuration. To prevent beans from being unintentionally applied to other Feign clients, place the configuration class in a package excluded from general component scanning (or manage bean scope explicitly). For bearer tokens, the interceptor must obtain a valid token from the auth layer without sharing tokens across tenants; never hardcode credentials.

**Sensitive headers:** Never log `Authorization`, `Cookie`, `Proxy-Authorization`, `Set-Cookie`, or personal data. If the client follows redirects to another host, check the HTTP transport's credential-forwarding policy.

## 10. JSON Body with @RequestBody, consumes, and produces

`@RequestBody` identifies the argument converted into the HTTP request payload:

~~~java
@PostMapping(
        value = "/orders",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
OrderDto createOrder(
        @RequestBody CreateOrderRequest body,
        @RequestHeader("Idempotency-Key") String key);
~~~

`SpringEncoder` typically uses Spring's `HttpMessageConverter` infrastructure to serialize the DTO according to `Content-Type`. With Jackson configured, a DTO like:

~~~java
public record CreateOrderRequest(String sku, int quantity) {}
~~~

can be sent as:

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: 65f4c0b4-1

{"sku":"KB-42","quantity":2}
~~~

This is an illustrative representation; additional headers such as `Content-Length` are determined by the HTTP transport. Do not set `Content-Length` manually when the library manages request framing.

### consumes vs. produces

| Attribute | Primarily Affects | Meaning |
| --- | --- | --- |
| `consumes = application/json` | Request **`Content-Type`** | Outgoing body is formatted as JSON |
| `produces = application/json` | Request **`Accept`** | Client expects a JSON representation from the server |
| `@RequestBody` | Request body | Selects the object/body for the encoder to process |
| Return type `OrderDto` | Response decoder | Converts received data into the DTO |

`Accept` is only content negotiation metadata; the server or gateway may still return another body, such as HTML on error. When parsing fails, distinguish decoding errors from HTTP status errors and network failures.

### Do Not Pass Multiple Request Bodies Arbitrarily

A Feign method normally has **a single encoded body**. If the API requires multiple fields in JSON, combine them into **one DTO**:

~~~java
public record CreateOrderRequest(
        String sku,
        int quantity,
        String sourceSystem) {}

@PostMapping(value = "/orders",
             consumes = MediaType.APPLICATION_JSON_VALUE)
OrderDto create(@RequestBody CreateOrderRequest body);
~~~

Do not declare two separate `@RequestBody` parameters expecting them to merge into one JSON object. For multipart requests, use multiple `@RequestPart` parameters rather than multiple independent JSON bodies.

### Putting a Body on GET Is Risky

Specifically avoid:

~~~java
// Avoid: a complex argument without declaring its parameter source.
@GetMapping("/products")
List<ProductDto> search(ProductSearchCriteria criteria);
~~~

Omitting an annotation can cause `SpringMvcContract`/the encoder to treat the object as a body, even causing unexpected HTTP method behavior in some Feign and transport combinations. For searches, write `@SpringQueryMap` or explicit `@RequestParam` arguments. GET bodies do not have universal interoperability semantics and are not consistently supported by all proxies and servers.

## 11. Multipart and Form Data with @RequestPart

When an API accepts files, a standard JSON body is not enough. Multipart splits the request body into parts, each with its own name and media type.

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.multipart.MultipartFile;

@PostMapping(
        value = "/documents",
        consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
UploadReceipt upload(
        @RequestPart("file") MultipartFile file,
        @RequestPart("category") String category);
~~~

With Spring Cloud OpenFeign and a multipart-capable encoder configured, the client builds parts corresponding to `file` and `category`. Test file bytes, filename, part `Content-Type`, boundary, size limits, and how the actual encoder handles `MultipartFile` or `Resource`.

**Distinction:**

- `@RequestBody`: typically for the entire JSON/XML body or a single payload.
- `@RequestPart`: identifies **one part** within a multipart request.
- `@RequestParam`: typically for query parameters; do not equate it with a multipart field simply because server-side Spring MVC can bind from multiple sources.

For large files, avoid holding the entire content on the heap if possible; choose an encoder/transport supporting streaming or enforce appropriate size limits. Never use a user-supplied filename directly as a filesystem path on the server.

### application/x-www-form-urlencoded

Some legacy APIs accept a form-encoded body:

~~~http
POST /token HTTP/1.1
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=catalog.read
~~~

This is a form body, **not** a query string. When integrating, use an encoder/form support compatible with your Spring Cloud OpenFeign version and test the actual wire request. Do not assume a `@RequestBody` DTO with form `Content-Type` will serialize properly the way JSON does.

## 12. @RequestMapping with params and headers

Beyond parameter annotations, `SpringMvcContract` also reads **attributes** on the mapping annotation.

~~~java
@PostMapping(
        value = "/inventory/{sku}/reservations",
        params = "mode=preview",
        headers = "X-Api-Version=2",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
ReservationPreview preview(
        @PathVariable("sku") String sku,
        @RequestBody ReservationRequest request);
~~~

In a Feign client, `params = "mode=preview"` describes a query parameter added to the request. `headers = "X-Api-Version=2"` describes a request header. While these two attributes also serve handler selection on a **Spring MVC server**, here **SpringMvcContract** processes them to construct the client's outbound request.

Expected request example:

~~~http
POST /api/v1/inventory/KB-42/reservations?mode=preview HTTP/1.1
X-Api-Version: 2
Content-Type: application/json
Accept: application/json

{"quantity":1}
~~~

If the server needs `mode` computed dynamically, use `@RequestParam("mode")` instead of hardcoding it in the annotation. Similarly, if `X-Api-Version` varies per request, use `@RequestHeader` or an appropriately scoped interceptor.

## 13. Mapping Lists, Maps, and Matrix Variables

Not every API uses only scalar parameters.

### Lists and Maps

- For query lists, choose `EXPLODED`, `CSV`, or whatever format the API server requires.
- For many structured query fields, `@SpringQueryMap` supports POJOs or Maps.
- Avoid relying on `Map.toString()` or Java's default `toString()` to serialize queries.
- When queries contain `null` values, test which keys are retained or omitted.
- Never place sensitive data in query strings: URIs are routinely recorded across network layers and monitoring tools.

### @MatrixVariable

Spring Cloud OpenFeign also supports matrix variables placed inside a path segment, for example:

~~~java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.MatrixVariable;

@GetMapping("/objects/links/{matrixVars}")
Map<String, String> links(
        @MatrixVariable Map<String, String> matrixVars);
~~~

An example matrix variable looks like `/objects/links/type=primary;lang=vi`. In OpenFeign, the path placeholder name **must match the matrix variable name** per Spring Cloud OpenFeign's rules, unlike some server-side Spring MVC binding cases. Only use matrix variables if both the API and intermediate proxies support semicolons in paths.

## 14. Does Response Mapping, Status Codes, and Errors Differ from Request Mapping?

`SpringMvcContract` determines **how the request is sent**. When a response arrives, Feign and Spring `Decoder`/`ErrorDecoder` determine what is returned to the caller.

| Return Type | What Is Received | When Appropriate |
| --- | --- | --- |
| `ProductDto` | Decoded response body as DTO | Main data is needed |
| `List<ProductDto>` | List of DTOs | API returns a JSON array |
| `ResponseEntity<ProductDto>` | Status, headers, and DTO body | Metadata/ETag/Location needed |
| `ResponseEntity<Void>` | Status and headers without a DTO body | DELETE, 202, or 204 |
| `void` | Caller does not inspect the body | Endpoint only needs to confirm success |
| `feign.Response` | Low-level response, potentially holding a body stream | Only when manual body control is required; resources must be closed |

Example when reading ETag:

~~~java
@GetMapping("/products/{id}")
ResponseEntity<ProductDto> getWithMetadata(
        @PathVariable("id") long id);
~~~

The caller can read:

~~~java
ResponseEntity<ProductDto> response =
        catalogClient.getWithMetadata(42);

String etag = response.getHeaders().getETag();
ProductDto product = response.getBody();
~~~

### FeignException vs. Transport Errors

Under default configuration, HTTP 4xx/5xx responses are routed through Feign's error path and typically produce an appropriate `FeignException`. However:

- HTTP **404** does not mean a Java method returns `null` by default; it normally throws an error unless special 404 handling is configured.
- `ErrorDecoder` can translate status and error bodies into application exceptions.
- Connection refused, DNS/TLS failures, or read timeouts are not the same as an HTTP 500 response.
- If the server returns 200 but the body fails to decode into the DTO, that is a representation/decoding error; do not log it as an HTTP 500 status the server never sent.
- Never log raw error bodies, tokens, or cookies; log status, request ID, and masked details.

Example status classification in the caller:

~~~java
import feign.FeignException;

try {
    ProductDto product = catalogClient.getById(42, requestId);
    // Process product...
} catch (FeignException.NotFound error) {
    // API returned 404; handle "not found" per business logic.
} catch (FeignException error) {
    // Record error.status(), request ID, and classify the error.
    // Do not write uncontrolled error bodies to logs.
}
~~~

`FeignException` can carry status and response details depending on the cause. For network errors where no response was received, inspect the cause and corresponding subtypes rather than assuming `status` has a valid HTTP code. If customizing `ErrorDecoder`, remember to bound body read size and manage stream lifecycles.

## 15. Correct Mapping Still Fails Without Proper Timeouts and Retries

Correct annotations only ensure the HTTP request is described accurately. They **do not** guarantee the client succeeds under slow networks, upstream failures, or traffic spikes.

Example per-named-client configuration:

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          catalog-api:
            connectTimeout: 3000
            readTimeout: 8000
~~~

These timeouts use **milliseconds** in the corresponding Spring Cloud OpenFeign configuration. `connectTimeout` controls connection establishment wait time; `readTimeout` relates to waiting for response data. Neither is the total deadline across multiple retries, body parsing, and downstream business steps.

In modern Spring Cloud OpenFeign, **`Retryer.NEVER_RETRY` is configured by default by Spring Cloud**, unlike plain Feign's default retryer. Do not teach or assume in code that every `IOException` will be retried automatically.

For a `POST` creating an order:

~~~java
@PostMapping(
        value = "/orders",
        consumes = MediaType.APPLICATION_JSON_VALUE)
OrderDto createOrder(
        @RequestBody CreateOrderRequest request,
        @RequestHeader("Idempotency-Key") String idempotencyKey);
~~~

If a timeout occurs after the server has received the body, the client cannot be sure the order was not created. When retrying, use an idempotency key/server reconciliation, cap attempts, and enforce a total deadline. Never use `@PostMapping` alone as a heuristic for whether retrying is safe.

### OpenFeign vs. WebClient

Spring Cloud OpenFeign is a **blocking declarative client** in standard usage. Although the interface looks concise, each synchronous call still holds a thread while waiting on HTTP. If a reactive pipeline with backpressure and cancellation is needed, `WebClient` or Spring HTTP Service Clients on the reactive stack is a different architectural choice; do not assume merely changing a Feign return type to `Mono<T>` provides a true reactive transport.

## 16. Common Spring MVC Contract Mistakes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Placing `@RequestMapping` on `@FeignClient` interface | Contract does not support class-level mapping | Use `@FeignClient(path=...)` and method-level mappings |
| Omitting explicit name in `@PathVariable` | Template mismatch or reliance on compiler metadata | Use `@PathVariable("id")` matching `{id}` |
| Confusing path variables and queries | URI does not match endpoint | Path uses `@PathVariable`; query uses `@RequestParam` |
| Unannotated complex DTO on GET | Query not sent as expected; may become a body | Use `@SpringQueryMap` or `@RequestParam` |
| Mixing native Feign `@RequestLine` with Spring MVC contract | Runtime contract ignores annotations | Stick to one consistent contract |
| Sending JSON without media type/encoder | Server returns 415 or malformed body | Set `consumes=application/json`, DTO, and right encoder |
| Treating `produces` as request `Content-Type` | Sends/reads wrong media type | `produces` sets `Accept`; `consumes` sets `Content-Type` |
| Hardcoding `Authorization` across multi-host/tenant clients | May leak tokens to wrong authority | Use scoped clients/interceptors; control hosts and redirects |
| Ignoring query list format | Server receives missing/wrong filters | Specify `@CollectionFormat` and test serialization |
| Using multiple `@RequestBody` parameters | Ambiguous body mapping or contract error | Combine into a single DTO or use multipart |
| Reading body from `feign.Response` without closing | Connection/resource leaks | Close response/body per contract |
| Expecting 404 to return `null` automatically | Unhandled `FeignException` | Handle 404 explicitly |
| Blindly retrying POST on lost response | May create duplicate transactions | Use idempotency keys, reconciliation, retry budget |
| Placing Feign config in global component scan | Interceptors/encoders may affect other clients | Restrict configuration package/scope |

## 17. Verifying the Exact Declared HTTP Contract

Checking that a Java method has the right annotations **is not enough**. You must observe the wire request that Feign actually transmits. A mock HTTP server such as WireMock or MockWebServer lets you control responses and capture the exact method, path, query, headers, and body.

### Sample Scenario

Suppose we call:

~~~java
catalogClient.search("bàn phím & chuột", null, 1);
~~~

The mock server should verify:

1. Method is **GET**, not unexpectedly POST.
2. Path is `/api/v1/products`.
3. Query `q` has a value that encodes/decodes accurately to `bàn phím & chuột`.
4. Query `page=1` is present.
5. Parameter `category` is handled per the absent/null contract, not serialized as the literal string `"null"`.
6. No unintended body or sensitive header is sent.

For POST:

~~~java
catalogClient.create(
        new CatalogFeignClient.CreateProductRequest(
                "USB-C adapter", "accessories"),
        "order-123");
~~~

The mock server should observe:

~~~http
POST /api/v1/products HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-123

{"name":"USB-C adapter","category":"accessories"}
~~~

JSON property ordering and some transport-level headers are not guaranteed to be identical across encoders. Rather than comparing raw request strings verbatim, verify **JSON structure** and key headers. When using `@SpringQueryMap`, check field names, null handling, lists, and dates. When using multipart, verify part names, MIME types, filenames, and actual bytes.

### Recommended Test Matrix

| Scenario | What Must Be Verified |
| --- | --- |
| GET with `@PathVariable` | Correct path segment substitution, special-character encoding |
| GET with `@RequestParam` | Correct query keys/values, optional and multi-value handling |
| `@SpringQueryMap` | Object becomes query params, not a request body |
| `@CollectionFormat(CSV)` | List formatted as required by the API |
| `@RequestHeader` | Exact header values, no unintended duplicates |
| POST/PUT JSON | Body encoded properly and `Content-Type`/`Accept` match |
| PATCH | Transport supports PATCH method and right patch media type |
| Multipart | Each part, filename, and content bytes match |
| 201 + Location | Metadata accessible when returning `ResponseEntity` |
| 204/HEAD | Does not attempt to parse nonexistent response body |
| 400/404/422 | Error statuses classified accurately without losing error codes |
| 429/503 | No retries outside policy; respects `Retry-After` when needed |
| DNS/TLS/connection reset | Distinguishes transport errors from HTTP statuses |
| Server closes body mid-stream | Does not return incomplete DTO; releases resources |
| Concurrent requests | No mixing of tenant tokens or correlation IDs |
| GET URI with `/` and Unicode | Path/query encoding matches contract |

Some tests must run with the real HTTP transport because pure contract tests do not catch TLS, proxy, connection pooling, and stream-interruption issues. When integrating Spring Cloud Contract, consult the documentation on lazy attribute resolution if Feign clients must be created in specialized test contexts.

## 18. Pre-Production Feign Contract Checklist

- [ ] Clients are registered via `@EnableFeignClients` with the right package/module scope.
- [ ] `name`, `url`, and `path` are used appropriately; no class-level `@RequestMapping`.
- [ ] Every method has an explicit HTTP verb mapping matching the server contract.
- [ ] `@PathVariable` names match placeholders and special characters are tested.
- [ ] Queries use `@RequestParam` or `@SpringQueryMap` properly; nulls and collection formats are tested.
- [ ] Dynamic headers use `@RequestHeader`; shared headers use appropriately scoped interceptors.
- [ ] `consumes` and `produces` match request/response body media types.
- [ ] JSON bodies use a single `@RequestBody` with the right DTO and encoder.
- [ ] Multipart uses `@RequestPart` and an encoder supporting each part properly.
- [ ] Return types (DTO/`ResponseEntity`/`void`) match status, body, and required metadata.
- [ ] `FeignException` from HTTP errors is distinguished from network, timeout, and decode errors.
- [ ] Connect/read timeouts, retry policy, idempotency, and total deadline are configured.
- [ ] `Authorization`, cookies, secret query params, and sensitive bodies are never logged.
- [ ] Real HTTP contract tests exist against a mock server covering method/path/query/header/body and error statuses.

## 19. Self-Check

1. What is the role of `SpringMvcContract`? Does it register inbound routes like `@RestController`?
2. Why use `@FeignClient(path="/api/v1")` instead of placing `@RequestMapping("/api/v1")` on the interface?
3. Where do `@PathVariable("sku")` and `@RequestParam("sku")` place the same SKU string in an HTTP request?
4. For a multi-field search DTO, why use `@SpringQueryMap` instead of `@RequestBody` on a GET?
5. What is the difference between `consumes` and `produces` on an outbound request?
6. When should you use `@RequestHeader` on a method versus a `RequestInterceptor`?
7. The client sends tags as `tag=a&tag=b`, but the server expects `tag=a,b`. Which annotation/configuration should you check?
8. Why shouldn't an order-creation request be retried unconditionally after a timeout?
9. How does returning `ResponseEntity<Void>` differ from `void` when an endpoint returns 204 or 202?
10. Does a test that merely stubs the Java method and asserts the DTO prove that Feign sends the exact URI/query/body?

**Suggested Answers:** (1) Reads annotations and converts them into Feign request metadata; it does not register inbound endpoints. (2) Class-level `@RequestMapping` on Feign clients is not supported; `path` is the proper base path. (3) Path segment vs. query string. (4) A search DTO must be encoded into query parameters, not a GET body. (5) Outbound `Content-Type` vs. outbound `Accept`. (6) Per-call changing headers vs. shared client-wide policy. (7) `@CollectionFormat(feign.CollectionFormat.CSV)`. (8) The server may have processed the request; idempotency/reconciliation is required. (9) `ResponseEntity` preserves status/headers, while `void` discards that metadata at the calling layer. (10) No; a mock HTTP server or contract/transport test is required to verify the wire request.

## References

- [Spring Cloud OpenFeign — Reference](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html): `@FeignClient`, `SpringMvcContract`, `@SpringQueryMap`, `@CollectionFormat`, mapping annotations, and named client configuration.
- [Spring Framework — Annotated Controllers](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller.html): meaning of `@RequestMapping`, `@PathVariable`, `@RequestParam`, `@RequestHeader`, `@RequestBody` in Spring MVC; distinguishing server roles from Feign clients.
- [Spring Framework — HTTP Message Conversion](https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html): media types and converters used to transform objects into representations.
- [OpenFeign — Core Repository](https://github.com/OpenFeign/feign): Feign architecture, `Contract`, `Encoder`, `Decoder`, `RequestInterceptor`, `ErrorDecoder`.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP method semantics, request targets, status codes, and headers.

**Conclusion:** The Spring MVC contract makes HTTP calls in Spring Cloud OpenFeign readable as Java interfaces, but correctness still depends on mapping **methods, paths, queries, headers, and bodies accurately**. Combining explicit contracts with wire-level request tests, classified error handling, and sound timeout/retry policies yields a reliable HTTP client for service integration.
