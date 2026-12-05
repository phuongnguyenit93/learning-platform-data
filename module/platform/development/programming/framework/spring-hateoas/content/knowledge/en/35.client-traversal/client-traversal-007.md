# Traverson with HAL in Spring HATEOAS

A hypermedia client should start from an entry point URI and discover subsequent resources using link relations published by the server. If the client manually builds `/people`, `/orders/{id}`, or `/search` from URL conventions, it becomes coupled to the server's routing structure. When mappings change, the client has to be updated even though resource semantics remain unchanged.

Spring HATEOAS provides `Traverson`, a Java client for following chains of link relations in hypermedia APIs. With HAL, a client can start at the root resource, follow relations such as `people`, continue to `search` and then to a specific search relation, expand URI templates, and convert responses into desired Java types. This lesson focuses on HAL navigation, typed response mapping, template handling, HTTP client configuration, and testing traversal behavior.

## 1. What Problem Does Traverson Solve?

Suppose a user management API has an entry point at `/api`. From the root, the server publishes a link to the `people` collection. The collection has a `search` link, and the search resource has a `by-last-name` link.

The client does not need to know whether those endpoints live at `/api/people`, `/api/people/search`, or another path structure. The client only needs to understand the relation chain:

```mermaid
flowchart TD
    A[API entry point] -->|people| B[People collection]
    B -->|search| C[Search resource]
    C -->|by-last-name| D[Search result]
    B -->|self| E[Current collection URI]
```

`Traverson` automatically sends requests to the current resource, reads HAL links, looks up the requested relation, and proceeds to the corresponding `href`. This approach decouples the client from concrete URL structures and lets the API change routes while preserving relation semantics.

## 2. Preparing Dependencies and Media Type

The client needs Spring HATEOAS to use `Traverson`, along with a Spring HTTP client to send requests. In a Spring Boot application, you can use the HATEOAS starter matching your managed Boot version; if managing dependencies directly, you need the `spring-hateoas` dependency and the corresponding Spring Web client.

HAL JSON uses the media type:

```java
import org.springframework.hateoas.MediaTypes;
```

`MediaTypes.HAL_JSON` represents `application/hal+json`. When initializing `Traverson`, pass the entry point and the media type provided by the API:

```java
Traverson traverson = new Traverson(
        URI.create("https://api.example.test/api"),
        MediaTypes.HAL_JSON
);
```

The URI here is the configured entry point of the API. After this step, subsequent steps should be determined by relations in responses rather than manually appending paths.

## 3. Following a Relation from the Entry Point

Suppose the root resource publishes a `people` link:

```json
{
  "_links": {
    "people": {
      "href": "https://api.example.test/api/people"
    }
  }
}
```

The client can follow that relation:

```java
import org.springframework.hateoas.client.Traverson;

Traverson traverson = new Traverson(
        URI.create("https://api.example.test/api"),
        MediaTypes.HAL_JSON
);

Object people = traverson
        .follow("people")
        .toObject(Object.class);
```

`follow("people")` instructs Traverson to find the link with the `people` relation in the representation at the entry point. `.toObject(...)` sends a request to the final link and converts the response into the requested type.

In real applications, use a concrete Java type instead of `Object.class` so the client can easily access content and links. The next section shows how to map a collection with generic types.

## 4. Mapping HAL Collections with ParameterizedTypeReference

HAL collections typically place items under `_embedded`. Each item can contain a payload along with its own links. Spring HATEOAS provides `CollectionModel` and `EntityModel` to represent this structure on the client side.

Suppose the API returns people with these attributes:

```java
public record Person(Long id, String firstName, String lastName) {}
```

Declare the collection type:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

ParameterizedTypeReference<CollectionModel<EntityModel<Person>>> peopleType =
        new ParameterizedTypeReference<>() {};

CollectionModel<EntityModel<Person>> people = traverson
        .follow("people")
        .toObject(peopleType);
```

`ParameterizedTypeReference` retains generic type information at runtime so Jackson can map the collection and each `EntityModel<Person>`. If you only pass `CollectionModel.class`, the client can lose item type information and end up handling payloads as untyped objects.

You can iterate over the items:

```java
for (EntityModel<Person> personModel : people) {
    Person person = personModel.getContent();
    System.out.println(person.firstName() + " " + person.lastName());
}
```

`CollectionModel` is the hypermedia container; `EntityModel` holds the content together with each item's links. Thus, the client can both read data and retrieve `self` or association links from the item model.

## 5. Following Multiple Consecutive Relations

A traversal can contain multiple relations. For example, the root has `people`, the collection has `search`, and the search resource has `by-last-name`:

```java
CollectionModel<EntityModel<Person>> result = traverson
        .follow("people", "search", "by-last-name")
        .toObject(peopleType);
```

Traverson processes each step in sequence:

1. GET the entry point.
2. Find the `people` link and GET the target.
3. Find the `search` link in the collection response and GET the target.
4. Find the `by-last-name` link in the search resource.
5. GET the final target and map the response into `CollectionModel<EntityModel<Person>>`.

The relation chain must accurately reflect the actual link structure. If the `search` relation does not exist in the collection response or `by-last-name` is not published, the traversal cannot complete. Inspect the HAL response at each step when developing the client.

## 6. Expanding URI Templates with Parameters

HAL can publish links as URI templates. For example, a search link with a `name` parameter:

```json
{
  "_links": {
    "by-last-name": {
      "href": "https://api.example.test/api/people/search/by-last-name{?name}",
      "templated": true
    }
  }
}
```

The client should not manually append `?name=...`. Pass template values to Traverson:

```java
Map<String, Object> parameters = Map.of("name", "Nguyen");

CollectionModel<EntityModel<Person>> result = traverson
        .follow("people", "search", "by-last-name")
        .withTemplateParameters(parameters)
        .toObject(peopleType);
```

Traverson expands the URI template based on the variable names published by the server. Values containing spaces, Vietnamese diacritics, or special characters are properly encoded by URI template expansion. Do not pre-encode values yourself unless you want them double-encoded.

Keys in the map must match template variables. If the server publishes `{?name,page,size}`, the client can supply `name`, `page`, and `size`; do not pass keys inferred from Java method names.

## 7. Combining Templates with Pagination

Search or collection links can include `page`, `size`, and `sort` parameters. If the server publishes a URI template for them, the client can provide the needed values:

```java
Map<String, Object> parameters = Map.of(
        "name", "Nguyen",
        "page", 0,
        "size", 20,
        "sort", "lastName,asc"
);

CollectionModel<EntityModel<Person>> result = traverson
        .follow("people", "search", "by-last-name")
        .withTemplateParameters(parameters)
        .toObject(peopleType);
```

Not every link is a URI template. If a link only publishes a static `href`, the client follows it as-is. When an API uses pagination links `next` and `prev`, the client should follow those relations instead of manually incrementing `page` or reconstructing the query string.

## 8. Using Relations Instead of Hardcoding URIs

A client becomes tightly coupled to the server if it writes:

```java
URI peopleUri = URI.create(baseUrl + "/api/people");
URI searchUri = URI.create(baseUrl + "/api/people/search/by-last-name?name=Nguyen");
```

These URIs force the client to know the base path, collection name, search path, and query parameters. When the server changes a prefix or reorganizes endpoints, the client must change.

With Traverson, only the entry point is initial configuration:

```java
CollectionModel<EntityModel<Person>> result = traverson
        .follow("people", "search", "by-last-name")
        .withTemplateParameters(Map.of("name", "Nguyen"))
        .toObject(peopleType);
```

The server can change the `href` of each relation while keeping relation semantics intact. The client keeps working as long as the entry point and the relations it relies on continue to be published according to the contract.

## 9. Retrieving Links from Embedded Items and Calling Concrete Resources

After fetching a collection, each `EntityModel<Person>` may contain a self link:

```java
for (EntityModel<Person> personModel : people) {
    Link self = personModel.getRequiredLink(IanaLinkRelations.SELF);
    URI personUri = self.toUri();
    // Use the HTTP client to GET the specific resource when loading details.
}
```

Traverson specializes in navigating chains of relations starting from an entry point. Once the client already has a concrete link from an embedded item and needs to call that URI, it can use `RestOperations` or an existing HTTP client to send the request. This still relies on the `href` published by the server rather than constructing URIs manually.

Example with `RestTemplate`:

```java
Person person = restTemplate.getForObject(personUri, Person.class);
```

If you need to preserve links in the detailed response, map it to `EntityModel<Person>` instead of plain `Person.class`.

## 10. Configuring the Underlying HTTP Client for Traverson

In real applications, a client may need timeouts, authentication, tracing, logging, or proxy settings. `Traverson` allows configuring the `RestOperations` used to send requests:

The following snippet assumes `RestTemplate` already has message converters configured to read HAL; how to register converters is shown right below.

```java
RestTemplate restTemplate = new RestTemplate();

restTemplate.getInterceptors().add((request, body, execution) -> {
    URI target = request.getURI();
    if (!"https".equalsIgnoreCase(target.getScheme())
            || !"api.example.test".equalsIgnoreCase(target.getHost())) {
        throw new IllegalStateException("Untrusted traversal target: " + target);
    }
    request.getHeaders().setBearerAuth(accessToken);
    return execution.execute(request, body);
});

Traverson traverson = new Traverson(
        URI.create("https://api.example.test/api"),
        MediaTypes.HAL_JSON
);
traverson.setRestOperations(restTemplate);
```

The interceptor attaches a bearer token to traversal requests. In real applications, the token should come from an appropriate credential/token provider mechanism and never be hardcoded in source code.

Configure connection and read timeouts on the HTTP client according to system requirements. With Spring Boot, you can configure a `RestTemplateBuilder` or a pre-configured `RestTemplate` bean and pass it to Traverson. Also make sure message converters can read HAL and the Java types required by the client.

If you create `RestTemplate` manually, register the appropriate hypermedia message converters. Spring HATEOAS configuration provides `HypermediaRestTemplateConfigurer`, which you can use to register converters:

```java
@Bean
RestTemplate restTemplate(HypermediaRestTemplateConfigurer configurer) {
    RestTemplate template = new RestTemplate();
    configurer.registerHypermediaTypes(template);
    return template;
}
```

Then pass that same bean into `traverson.setRestOperations(...)`. Do not replace the default converters with a list supporting only plain JSON if the client needs to read `CollectionModel`, `EntityModel`, or HAL links.

## 11. Handling Authentication and Authorization

If an API requires authentication, every request sent by Traverson during a traversal needs appropriate authentication credentials. An interceptor is a suitable place to attach shared headers, but you should not assume an access token can be used indefinitely.

Key principles:

- Retrieve tokens from the security context or a token provider.
- Refresh expired tokens according to your system's flow.
- Do not write tokens or secrets to logs.
- Do not forward credentials to another host if a traversal link points to an untrusted domain.
- Handle `401 Unauthorized` and `403 Forbidden` contextually; do not automatically retry indefinitely.
- The server still enforces permissions on every resource and action.

Clients should not assume every link in a response points to the same origin. If an API allows cross-domain links, enforce a clear policy on redirects and credential forwarding.

## 12. Reading Relations and Content from Responses

Traverson can map the final response to `EntityModel`, `CollectionModel`, or a DTO. When you need to inspect links on a representation, use Spring HATEOAS's API:

```java
EntityModel<Person> personModel = traverson
        .follow("people", "some-person")
        .toObject(new ParameterizedTypeReference<>() {});

Link self = personModel.getRequiredLink(IanaLinkRelations.SELF);
Optional<Link> orders = personModel.getLink("orders");
```

This is an illustrative example where the API actually publishes a `some-person` relation and returns an item representation. If an item only appears inside `_embedded`, retrieve the item from `CollectionModel` first and then read that item's links.

`getRequiredLink(...)` is appropriate when a relation is mandatory by contract. `getLink(...)` is appropriate for optional relations; the client must decide what to do when the link is absent.

## 13. Testing Traversal with MockRestServiceServer

You can test Traverson without running a real server by supplying a `RestTemplate` bound to `MockRestServiceServer`:

In the test class, inject `HypermediaRestTemplateConfigurer` provided by Spring HATEOAS configuration to register HAL converters on the mock `RestTemplate`. For example, declare the field `@Autowired HypermediaRestTemplateConfigurer hypermediaRestTemplateConfigurer;`.

```java
URI entryPoint = URI.create("https://api.example.test/api");
RestTemplate restTemplate = new RestTemplate();
hypermediaRestTemplateConfigurer.registerHypermediaTypes(restTemplate);
MockRestServiceServer server = MockRestServiceServer
        .bindTo(restTemplate)
        .build();

server.expect(requestTo(entryPoint))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withSuccess("""
                {
                  "_links": {
                    "people": {
                      "href": "https://api.example.test/api/people"
                    }
                  }
                }
                """, MediaTypes.HAL_JSON));

server.expect(requestTo("https://api.example.test/api/people"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withSuccess("""
                {
                  "_embedded": { "people": [] },
                  "_links": {
                    "self": {
                      "href": "https://api.example.test/api/people"
                    }
                  }
                }
                """, MediaTypes.HAL_JSON));

Traverson traverson = new Traverson(entryPoint, MediaTypes.HAL_JSON);
traverson.setRestOperations(restTemplate);

CollectionModel<EntityModel<Person>> result = traverson
        .follow("people")
        .toObject(peopleType);

assertThat(result).isNotNull();
assertThat(result.getContent()).isEmpty();
server.verify();
```

The test needs static imports for matchers from `MockRestRequestMatchers` and `MockRestResponseCreators`, along with `HttpMethod`. If the application uses different converters or custom HAL configuration, bind the same `RestTemplate` configuration used by the production client.

Also test multi-step traversals and URI templates to verify that the final request uses the properly expanded URI. For templates, check that query parameters are encoded and server responses carry the right media type.

## 14. Handling Errors When Relations Do Not Exist or Requests Fail

A traversal can fail at multiple steps:

| Scenario | Possible cause | How to handle |
| --- | --- | --- |
| Relation does not exist | Server did not publish the relation or rel name is wrong. | Check the HAL response and relation contract. |
| URI template missing variable | Client did not pass all required template parameters. | Match map keys against variables in `href`. |
| `404 Not Found` | Link points to a deleted resource or obsolete route. | Handle the error and check server consistency. |
| `401 Unauthorized` | Missing or expired credentials. | Authenticate/refresh token per policy. |
| `403 Forbidden` | User lacks permission for the target. | Display an appropriate status; do not retry blindly. |
| `406 Not Acceptable` or conversion error | Server does not support the media type or client lacks a converter. | Check `Accept`, `Content-Type`, and message converters. |
| Timeout or network error | Slow server, network interruption, or unreachable URI. | Apply timeouts, bounded retries, and telemetry. |

Do not catch every exception and return an empty collection. Doing so turns communication failures into fake business results and makes the client hard to diagnose. Distinguish HTTP errors, mapping errors, and genuine empty collections.

## 15. Traverson and Pagination Traversal

When a collection response has a `next` link, the client can extract that relation and continue making requests. When the server returns pagination links, use the link's URI rather than calculating `page + 1` manually.

For example, after receiving a page model:

```java
Optional<Link> next = page.getLink(IanaLinkRelations.NEXT);

if (next.isPresent()) {
    URI nextPage = next.get().toUri();
    // Use RestOperations to GET nextPage with Accept: application/hal+json.
}
```

For a `next` link obtained from an existing representation, you can use `RestOperations` to GET that URI. Traverson is typically used to follow a relation chain from the entry point; fetching the next page from an existing model can be simpler by calling the HTTP client directly with the provided link.

The server is responsible for preserving filters, sorting, and page size in pagination links. The client should not reconstruct those query parameters. If the `next` relation is absent, the client has reached the end of the page chain according to the current representation.

## 16. Traverson Does Not Replace Every Client Workflow

Traverson focuses on discovering and GETting resources via link relations. It does not automatically turn every affordance into a request body, replace validation, or execute entire business workflows on its own.

If an API publishes HAL-FORMS templates or affordances for POST/PATCH operations, the client needs to read operation metadata and construct the corresponding requests using an appropriate HTTP client. Traverson can help locate the resource containing the link/template, but it is not a full form engine.

For non-HAL responses, verify the media type and supported converters. Examples in this lesson use `MediaTypes.HAL_JSON`; do not assume Traverson can read every hypermedia format without additional configuration.

## 17. Common Mistakes

**Hardcoding URIs after the entry point.** Use `follow(...)` with relations so the server controls `href`.

**Using the wrong relation name.** Relations must match the vocabulary published by the server; `people`, `search`, and `by-last-name` are distinct steps in the traversal.

**Forgetting to declare the HAL media type.** Initialize Traverson with `MediaTypes.HAL_JSON` and verify the server returns `application/hal+json`.

**Mapping generic collections with a raw class.** Use `ParameterizedTypeReference<CollectionModel<EntityModel<T>>>` to preserve item types.

**Manually appending query strings to URI templates.** Use `.withTemplateParameters(...)` so expansion and encoding are handled properly.

**Assuming Traverson automatically understands every embedded item.** Embedded items are content inside a collection; map to `CollectionModel` and then read each item's links.

**Failing to configure authentication on every request.** Configure `RestOperations` with an interceptor or appropriate credential mechanism.

**Ignoring missing-relation errors.** Inspect the HAL response at each step and distinguish communication errors from empty collections.

**Using Traverson for all HTTP methods.** Use an appropriate HTTP client for POST, PATCH, DELETE, or affordance operations.

## 18. Practice Exercise and Completion Criteria

Write a Java client to discover a user management API:

1. Configure the API entry point and `MediaTypes.HAL_JSON`.
2. Call `follow("people")` to read the collection.
3. Map the response to `CollectionModel<EntityModel<Person>>` using `ParameterizedTypeReference`.
4. Read the payload and `self` link of each item.
5. Follow the chain `people`, `search`, `by-last-name` to find people by last name.
6. Pass the `name` template parameter using `withTemplateParameters(...)`.
7. Retrieve the `next` link from the page model and fetch the next page using an HTTP client.
8. Configure `RestOperations` to send a bearer token and appropriate timeouts.
9. Write tests with `MockRestServiceServer` for single-step traversal, multi-step traversal, and URI templates.
10. Test missing relations, authentication failures, timeouts, and unsupported media types.
11. Confirm the client does not concatenate paths or manually compute pagination URLs.

You have mastered Traverson when you can start from an entry point, follow multiple HAL relations, map resources and collections into Java types, expand URI templates, use server-published links to continue navigation, and handle HTTP errors cleanly. Such a client depends on hypermedia semantics rather than internal URL structures, allowing the API and client to evolve more independently.

## Official References

- [Spring HATEOAS Reference Documentation – Traverson](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client.traverson)
- [Traverson API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.html)
- [Spring HATEOAS Reference Documentation – HAL](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)
- [Spring Framework – REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)
