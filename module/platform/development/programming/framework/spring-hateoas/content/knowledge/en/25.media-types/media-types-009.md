# Fallback representations in Spring HATEOAS

When an API uses Spring HATEOAS, the server typically wants to return a HAL representation to expose links and embedded resources. However, some older clients only send `Accept: application/json` because they understand JSON but have not explicitly declared the HAL media type. Spring Boot provides a compatibility fallback behavior: by default, requests accepting `application/json` can still receive a HAL response with `Content-Type: application/hal+json`.

This behavior is controlled by the `spring.hateoas.use-hal-as-default-json-media-type` property. Understanding this fallback helps an API support legacy clients while advertising the proper media type, avoiding confusion between HAL JSON and plain JSON.

## 1. What is a fallback representation?

A fallback representation is the representation the server selects in a specific content negotiation scenario when the client does not explicitly request the server's preferred hypermedia media type. In Spring Boot, the key scenario is when a client sends:

~~~http
GET /orders/42 HTTP/1.1
Accept: application/json
~~~

If the HAL fallback is enabled, Spring HATEOAS can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
~~~

The body is still JSON, but has HAL structure:

~~~json
{
  "id": 42,
  "status": "PAID",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "items": {
      "href": "/orders/42/items"
    }
  }
}
~~~

Key takeaway: the server does not switch the response to plain JSON merely because the client wrote `application/json` in `Accept`. It uses HAL as the default JSON representation for that request.

This is a specific compatibility rule of Spring Boot and Spring HATEOAS. It is not a general mechanism for picking arbitrary alternative media types in every case.

## 2. Why does Spring Boot use HAL as the fallback for application/json?

HAL uses JSON syntax while adding hypermedia conventions such as `_links` and `_embedded`. Many clients can parse JSON syntax without changing their parser, while HAL-aware clients can discover relations and navigate links.

Example of the same order resource:

Plain JSON:

~~~json
{
  "id": 42,
  "status": "PAID"
}
~~~

HAL JSON:

~~~json
{
  "id": 42,
  "status": "PAID",
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  }
}
~~~

Returning HAL to clients accepting JSON can help an API gradually transition to hypermedia without requiring every client to immediately send `Accept: application/hal+json`.

However, the two media types are not semantically identical:

- `application/json` specifies only JSON syntax and rules.
- `application/hal+json` specifies a JSON representation following HAL conventions.
- A JSON-only client can read data fields, but may not know how to handle `_links` or `_embedded`.

Therefore, declare the exact `Content-Type` the server actually returns. Do not put `application/json` in the response header if the body is produced under the HAL contract.

## 3. Property controlling the fallback

Spring Boot provides the property:

~~~properties
spring.hateoas.use-hal-as-default-json-media-type=true
~~~

The default value is `true`. When enabled, the HAL processor can serve requests accepting `application/json` in addition to the specific HAL media type `application/hal+json`.

| Value | Behavior |
|---|---|
| `true` | Allows HAL responses to be sent for requests accepting `application/json` |
| `false` | Does not use `application/json` as a fallback media type for the HAL converter; clients must request the configured media type |

This property controls how Spring HATEOAS handles media types on the response side. It does not change the Java type of a DTO, automatically convert entities into HAL, or determine the endpoint's HTTP method.

Nor does this property replace the `produces` condition on a controller mapping. If an endpoint declares an overly narrow `produces`, handler selection may reject the request before message converters apply the fallback. When using `produces`, ensure it aligns with the media types clients actually send and verify with HTTP requests.

## 4. Processing flow with fallback enabled

Suppose a controller returns `EntityModel<OrderDto>` and the representation has a self link. The client sends a request:

~~~http
GET /orders/42
Accept: application/json
~~~

With default configuration, the result can be:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
~~~

~~~json
{
  "id": 42,
  "status": "PAID",
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  }
}
~~~

When the client requests HAL explicitly:

~~~http
GET /orders/42
Accept: application/hal+json
~~~

the server also returns HAL. The difference lies in the first request using the generic JSON media type, whereas the second explicitly requests the hypermedia media type.

The table below summarizes:

| Request Accept | Fallback enabled | Expected response Content-Type |
|---|---|---|
| `application/hal+json` | Yes | `application/hal+json` |
| `application/json` | Yes | `application/hal+json` |
| `application/json` | Disabled | Depends on other configured representations and converters |
| `application/xml` | Enabled or disabled | Succeeds only if the endpoint supports XML |

The fallback only applies to the relationship between `application/json` and HAL. It does not automatically create XML, CBOR, or custom media type serializers.

## 5. Disabling the fallback when strict content negotiation is needed

If the API contract requires clients to specify the hypermedia media type explicitly, the fallback can be disabled:

~~~properties
spring.hateoas.use-hal-as-default-json-media-type=false
~~~

Afterward, clients must request the HAL media type:

~~~http
GET /orders/42
Accept: application/hal+json
~~~

When disabling the fallback, do not assume every `RepresentationModel` will automatically serialize to plain JSON if a client sends `Accept: application/json`. Representation models carry hypermedia-specific structure and metadata; turning off one media type mapping does not automatically create an alternative serializer.

If the API needs to support plain JSON alongside HAL, explicitly design representations and converters for both contracts. For example, one endpoint can return a plain DTO for `application/json`, while another endpoint or mapping returns `EntityModel` for `application/hal+json`. Exact organization depends on the architecture and Spring Boot/Spring HATEOAS version.

## 6. Distinguishing HAL fallback from a separate JSON representation

A common design mistake is assuming that disabling the fallback automatically restores plain JSON for all responses. In reality, the property only controls whether the HAL converter accepts `application/json` as a substitute media type.

| Requirement | Design approach |
|---|---|
| Legacy clients send application/json while API still wants to expose HAL | Keep the default fallback |
| Clients must explicitly declare HAL | Disable fallback and require application/hal+json |
| API needs both plain JSON and HAL | Create suitable representations/converters for each media type |
| API needs a custom hypermedia media type | Register HypermediaMappingInformation |
| Want to register a media type alias for HAL JSON | Configure `HalConfiguration.withMediaType(...)` |
| Only want to customize how HAL renders links | Configure HalConfiguration |

Plain JSON should be produced from DTOs or representations designed for that JSON contract. Do not use disabling the fallback as a way to hide links from a representation that the server still builds around a HATEOAS model.

## 7. Configuring HalConfiguration and HypermediaMappingInformation

When changing the fallback, Spring Boot recommends configuring Spring HATEOAS to match the media types the application intends to provide. Two common components have different goals.

### HalConfiguration

`HalConfiguration` can register additional media type aliases for HAL JSON using `withMediaType(...)`. This alias still uses HAL structure; it does not produce plain JSON or a completely different serializer.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.mediatype.hal.HalConfiguration;
import org.springframework.http.MediaType;

@Configuration
class HalMediaTypeConfiguration {

    @Bean
    HalConfiguration halConfiguration() {
        return new HalConfiguration()
            .withMediaType(
                MediaType.parseMediaType("application/vnd.acme.hal+json")
            );
    }
}
~~~

After configuring this, clients can request the `application/vnd.acme.hal+json` alias media type to receive a HAL representation. This approach is helpful when wanting a custom vendor media type while keeping the HAL serializer.

If you want to combine a media type alias and a link rendering policy in the same bean, configure it as follows:

~~~java
import org.springframework.hateoas.mediatype.hal.HalConfiguration;
import org.springframework.hateoas.mediatype.hal.HalConfiguration.RenderSingleLinks;
import org.springframework.http.MediaType;

@Bean
HalConfiguration halConfiguration() {
    return new HalConfiguration()
        .withMediaType(
            MediaType.parseMediaType("application/vnd.acme.hal+json")
        )
        .withRenderSingleLinks(RenderSingleLinks.AS_ARRAY);
}
~~~

This example combines a media type alias and a link rendering policy. By default HAL usually renders a single link as an object; the configuration above requests rendering single-link relations as an array. `HalConfiguration` is not a general converter from HAL to plain JSON; it adjusts media type aliases and HAL rendering policies.

### HypermediaMappingInformation

If you need to register a custom hypermedia media type, Spring HATEOAS provides the `HypermediaMappingInformation` SPI. An implementation describes supported media types and provides corresponding Jackson configuration.

A custom configuration has the general form:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.HypermediaMappingInformation;
import org.springframework.http.MediaType;
import tools.jackson.databind.JacksonModule;

@Configuration
class AcmeHypermediaConfiguration
        implements HypermediaMappingInformation {

    @Override
    public List<MediaType> getMediaTypes() {
        return List.of(
            MediaType.parseMediaType(
                "application/vnd.acme.order+json"
            )
        );
    }

    @Override
    public JacksonModule getJacksonModule() {
        return new AcmeHypermediaJacksonModule();
    }

    @Bean
    AcmeLinkDiscoverer acmeLinkDiscoverer() {
        return new AcmeLinkDiscoverer();
    }
}
~~~

`AcmeHypermediaJacksonModule` and `AcmeLinkDiscoverer` are application-provided implementations. The module handles serialization/deserialization of the representation in the custom format; the `LinkDiscoverer` helps client-side support find links by relation.

The example uses Spring HATEOAS 3.1.x API signatures with Jackson 3. In Spring HATEOAS 2.x versions, Jackson types and some configuration methods may differ; use the exact API matching your application's dependency version.

Do not create a custom media type merely to rename `application/hal+json`. Use the custom SPI when the application genuinely has a distinct representation contract.

## 8. Role of Spring Boot auto-configuration

When using Spring Boot with the appropriate Spring HATEOAS starter, auto-configuration registers the components needed to serialize representation models and support hypermedia. Consequently, most applications do not need to declare `@EnableHypermediaSupport` manually.

If you manually enable `@EnableHypermediaSupport`, the application takes over direct control of hypermedia configuration. Spring Boot notes that doing so disables certain `JsonMapper` customizations previously applied by auto-configuration.

Therefore:

- Prefer auto-configuration when there are no special customization requirements.
- Use `@EnableHypermediaSupport` only when you need explicit control over media types or hypermedia configuration.
- Do not register duplicate modules/converters already configured by Boot.
- After changing fallback settings, re-test serialization and content negotiation at the HTTP level.

For Spring WebFlux, `spring-boot-starter-hateoas` is the starter intended for Spring MVC. WebFlux applications use the `spring-hateoas` dependency directly alongside `spring-boot-starter-webflux` and need to verify codec configuration compatible with the reactive stack.

## 9. Fallback representations are not error representations

Do not confuse the HAL fallback with representations used for HTTP errors.

The HAL fallback answers: when a client accepts `application/json`, does the server allow returning HAL JSON?

Error representations answer a different question: when a request fails, which media type does the server use to describe the error? For example, `application/problem+json` can represent error details per Problem Details.

The two mechanisms are independent:

| Concept | Purpose |
|---|---|
| HAL fallback for application/json | Select HAL as the response for requests accepting JSON |
| Problem Details | Describe HTTP errors in a structured manner |
| Default content type | Select a media type when no specific choice is provided by the negotiation strategy |
| Custom hypermedia mapping | Register a custom media type and serializer |

The `spring.hateoas.use-hal-as-default-json-media-type` property does not configure status codes, error handlers, or Problem Details.

## 10. Testing fallback behavior with MockMvc

Test the actual `Accept` and `Content-Type` headers rather than checking only the Java object returned by a controller.

When the default fallback is enabled:

~~~java
mockMvc.perform(
        get("/orders/42")
            .accept(MediaType.APPLICATION_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaTypes.HAL_JSON
    ))
    .andExpect(jsonPath("$._links.self.href").exists());
~~~

Testing a client requesting HAL explicitly:

~~~java
mockMvc.perform(
        get("/orders/42")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaTypes.HAL_JSON
    ));
~~~

When the fallback is disabled, tests must reflect the contract the application actually configures. If an endpoint supports plain JSON via a DTO:

~~~java
mockMvc.perform(
        get("/orders/42/summary")
            .accept(MediaType.APPLICATION_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON
    ))
    .andExpect(jsonPath("$.id").value(42))
    .andExpect(jsonPath("$._links").doesNotExist());
~~~

The last example assumes the summary endpoint returns a plain DTO and has a matching JSON converter. Do not apply this expectation to an endpoint returning `EntityModel` if the application has not defined a serializer for the plain JSON contract.

Scenarios to verify:

- `Accept: application/json` with fallback enabled receives `Content-Type: application/hal+json`.
- `Accept: application/hal+json` is always handled per HAL configuration.
- With fallback disabled, `application/json` succeeds only if a suitable representation/converter exists.
- HAL responses still include `_links` and `_embedded` per contract.
- Plain JSON responses do not accidentally expose internal `RepresentationModel` structure.
- Custom media types have accurate `Content-Type`, serializers, and link discovery.
- Responses varying by `Accept` have an appropriate caching policy.

## 11. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Thinking application/json always means plain JSON | Client receives HAL even though it only requested JSON | Check response Content-Type and the fallback property |
| Disabling the property without configuring an alternative representation | May fail to find a matching converter or fail serialization | Register appropriate mappings/serializers and test |
| Using HalConfiguration to produce plain JSON | Wrong configuration target | Use JSON DTOs/converters or HypermediaMappingInformation |
| Assuming the fallback applies to every Accept header | Misunderstanding the property's scope | The property only controls HAL responses for requests accepting application/json |
| Returning EntityModel and expecting Jackson to strip links when fallback is off | Representation still carries hypermedia structure | Create a dedicated DTO for plain JSON |
| Enabling @EnableHypermediaSupport without checking Boot auto-config | May lose Boot's JsonMapper customizations | Enable only when needed and re-verify converters |
| Testing only status 200 | Fails to catch wrong media types | Check both Content-Type and body structure |

## 12. Workflow for choosing a fallback representation

When designing fallbacks for a Spring HATEOAS API, follow this sequence:

1. Determine whether clients understand HAL or only send `Accept: application/json`.
2. If you want to support legacy clients with HAL, keep `spring.hateoas.use-hal-as-default-json-media-type=true`.
3. If you want strict content negotiation, set the property to `false` and require clients to send explicit hypermedia media types.
4. If plain JSON is required, create dedicated DTOs/representations and converters for `application/json`.
5. If a custom hypermedia media type is required, implement `HypermediaMappingInformation`.
6. If only HAL rendering behavior needs adjustment, use `HalConfiguration`.
7. Check the impact of auto-configuration and `@EnableHypermediaSupport`.
8. Test `Accept`, `Content-Type`, body, links, and serialization errors with MockMvc or WebTestClient.

Fallback representations help Spring Boot serve HAL to clients that only accept `application/json`. This mechanism is convenient for compatibility, yet it does not mean HAL and plain JSON are the same contract. When disabling the fallback, the application must clearly declare media types and configure serializers matching each representation the API supports.

## References

- [Spring Boot Reference — Spring HATEOAS](https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html)
- [Spring HATEOAS Reference — Media types](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes)
- [HypermediaMappingInformation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/config/HypermediaMappingInformation.html)
