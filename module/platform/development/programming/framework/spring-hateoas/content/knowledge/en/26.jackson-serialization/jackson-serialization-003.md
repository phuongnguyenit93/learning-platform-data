# JSON properties of a link

In Spring HATEOAS, `Link` is a value object describing a link via its target URI, relation, and metadata. When a representation is returned as HAL JSON, Jackson does not serialize `Link` like an ordinary Java bean. Spring HATEOAS registers HAL-specific Jackson configuration to place link properties into the exact structure defined by the format.

The key point is that the relation does not live inside the link object. In HAL, the relation becomes a property name at the `_links` level; the inner object contains `href` and metadata such as `type`, `title`, `hreflang`, or `deprecation`. Therefore, `Link.getRel()` is needed when organizing `_links`, but does not appear as a `rel` property inside each link object.

This lesson belongs to the **Jackson serialization** chapter in the **SPRING_HATEOAS** module, focusing on the mapping between `Link` in Java and JSON properties, the role of the HAL Jackson module/mixin, serialized properties, configuring link rendering, and testing actual JSON output.

After this lesson, you will be able to:

- Distinguish relation keys in `_links` from properties inside a link object.
- Recognize standard JSON properties such as `href`, `templated`, `type`, `title`, `hreflang`, `deprecation`, `name`, and `profile`.
- Understand why HAL requires a Jackson module and `LinkMixin`.
- Create links with metadata using the `Link` API instead of manually constructing JSON.
- Configure how a relation with a single link or multiple links is rendered.
- Distinguish link properties from content DTO properties.
- Test serialization via MockMvc and JSONPath.

## 1. Link in Java and link in JSON

In Java, a link is represented by `org.springframework.hateoas.Link`. A `Link` object carries information such as:

- Target URI (`href`).
- Link relation (`LinkRelation`).
- Target media type (`type`).
- Title (`title`).
- Language (`hreflang`).
- Deprecation status (`deprecation`).
- Distinguishing name (`name`).
- Profile (`profile`).
- URI template information.

Example creating links:

```java
import org.springframework.hateoas.Link;

Link self = Link.of("https://api.example.com/orders/42")
        .withSelfRel();

Link help = Link.of("https://docs.example.com/orders")
        .withRel("help")
        .withType("text/html")
        .withTitle("Order guide")
        .withHreflang("vi");
```

When these links are attached to an `EntityModel` and serialized as HAL, they do not become a Java bean array with every getter. HAL has its own structure:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "help": {
      "href": "https://docs.example.com/orders",
      "type": "text/html",
      "title": "Order guide",
      "hreflang": "vi"
    }
  }
}
```

Here `self` and `help` are relation keys; `href`, `type`, `title`, and `hreflang` are JSON properties inside the link object.

## 2. Relation is not a JSON property inside the link object

A common mistake is expecting JSON with this structure:

```json
{
  "_links": {
    "self": {
      "rel": "self",
      "href": "https://api.example.com/orders/42"
    }
  }
}
```

This is not how HAL represents relations. In HAL, the relation is already the `self` property name under `_links`, so the link object only needs to describe the target and metadata:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    }
  }
}
```

Spring HATEOAS uses a HAL-specific `LinkMixin` to prevent serializing the `rel` attribute as a separate property. When adding a link with `model.add(link)`, the framework takes the link's relation to group the link under the right key in `_links`.

Therefore, if you need to change a relation, use `withRel(...)` or `withSelfRel()` on `Link`. Do not add a `rel` field to a DTO expecting the HAL serializer to change the link's relation.

## 3. Standard JSON properties of a link

A HAL link object supports the following properties:

| JSON property | Meaning | Corresponding Spring HATEOAS API |
|---|---|---|
| `href` | URI reference of the link target | `getHref()`, `Link.of(...)`, `withHref(...)` |
| `templated` | `href` contains a URI template that must be expanded | `isTemplated()`, `Link.of(UriTemplate, rel)` |
| `type` | Hint for the media type of the target resource | `getType()`, `withType(...)` |
| `deprecation` | URI of documentation describing the deprecated link/relation | `getDeprecation()`, `withDeprecation(...)` |
| `name` | Secondary name to distinguish links sharing a relation | `getName()`, `withName(...)` |
| `profile` | Profile URI describing the semantics of the target resource | `getProfile()`, `withProfile(...)` |
| `title` | Human-readable title for the link | `getTitle()`, `withTitle(...)` |
| `hreflang` | Language of the target resource | `getHreflang()`, `withHreflang(...)` |

`href` is the core property of a link object. The remaining properties are optional metadata. If a piece of metadata has no value, the HAL serializer typically omits the corresponding property from JSON. `templated` is written when the link is actually a URI template; ordinary links do not need `templated: false`.

Do not arbitrarily add every property to every link. Only expose metadata when clients can use it to select a resource, display a label, identify a language, or understand the link's lifecycle.

## 4. `type` and `media` are not the same concept

Spring HATEOAS `Link` has both `withType(...)` and `withMedia(...)` APIs, but the two attributes have different meanings in the link model. `type` describes the expected media type of the target resource, such as `application/pdf` or `text/html`. `media` is a different attribute in the Web Linking model, generally related to the media conditions to which the link applies.

For a HAL link object, the standard property exposed for the target resource's media type is `type`. Do not rename `type` to `media` or invent a `mediaType` JSON property when the HAL contract does not define it. If using a different hypermedia media type, check that media type's serializer to see which attributes are rendered.

Example:

```java
Link pdf = Link.of("/orders/42.pdf")
        .withRel("alternate")
        .withType("application/pdf")
        .withTitle("Download order PDF");
```

Corresponding HAL output:

```json
{
  "_links": {
    "alternate": {
      "href": "/orders/42.pdf",
      "type": "application/pdf",
      "title": "Download order PDF"
    }
  }
}
```

## 5. URI templates and the `templated` property

When `href` contains URI template variables, HAL needs to expose `templated: true` so clients know they must expand the template before sending a request.

```java
import org.springframework.hateoas.Link;

Link search = Link.of("/orders{?status,page}", "search");
```

The HAL representation looks like:

```json
{
  "_links": {
    "search": {
      "href": "/orders{?status,page}",
      "templated": true
    }
  }
}
```

Clients inspect `templated` to know `href` must be expanded according to URI Template rules before use. If the link is a concrete URI such as `/orders/42`, the `templated` property is unnecessary.

In Java, you can check `link.isTemplated()` or retrieve details from `link.getTemplate()`. Do not manually check whether the string contains `{` to decide every case; using the `Link` API ensures compliance with how Spring HATEOAS parses URI templates.

## 6. How Spring HATEOAS and Jackson produce JSON properties

Spring HATEOAS integrates with Jackson through modules and mixins dedicated to each hypermedia media type. For HAL, `HalJacksonModule` registers serializers/deserializers and `LinkMixin` customizes how Jackson sees `Link`.

`LinkMixin` plays an important role:

- Prevents `rel` from appearing inside the link object, since the relation is already used as the key in `_links`.
- Exposes HAL-relevant metadata getters such as `getTitle()`, `getType()`, `getHreflang()`, `getName()`, `getProfile()`, and `getDeprecation()`.
- Exposes URI template status via `isTemplated()`.
- Keeps `href` as the target URI of the link.

In a Spring application, enable HAL support so the framework registers the corresponding Jackson configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
```

In Spring Boot, the starter and auto-configuration may already set up hypermedia support according to the application configuration. When that configuration is already in place, there is no need to register duplicate modules or create another separate `ObjectMapper` for HAL responses.

Do not serialize `Link` manually with an empty `ObjectMapper` expecting HAL-like output. A mapper without the HAL module will not know how to group relations into `_links` or apply the media type's rules. Use the mapper/converter configured by Spring for HAL.

## 7. Why should you not use `@JsonProperty` to rename Link fields?

`@JsonProperty` is appropriate for defining the JSON name of properties belonging to DTOs or models controlled by the application. For example:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public record OrderResponse(
        @JsonProperty("order_code") String code,
        String status
) {}
```

When serializing content, the `code` field becomes `order_code`. This annotation affects the JSON property of the content DTO.

For links, `href`, `title`, `type`, and other properties are defined by the HAL serializer/mixin. Do not try to add `@JsonProperty("url")` onto a `Link` getter or wrap `Link` in a custom DTO just to rename `href` to `url`, because the output will no longer conform to the standard HAL structure.

If the API needs a JSON format other than HAL, choose an appropriate media type or implement a custom hypermedia media type with its own Jackson module. Do not alter HAL semantics merely to satisfy an internal field naming convention.

## 8. Building JSON properties with the Link API

The `with...` methods on `Link` return a new link with the corresponding metadata. Because `Link` is immutable, keep the returned result of each call:

```java
import org.springframework.hateoas.Link;

Link help = Link.of("https://docs.example.com/orders")
        .withRel("help")
        .withTitle("Order documentation")
        .withType("text/html")
        .withHreflang("vi");

Link legacy = Link.of("/legacy/orders/42")
        .withRel("legacy-order")
        .withName("legacy")
        .withDeprecation("https://docs.example.com/deprecations/orders-v1")
        .withProfile("https://api.example.com/profiles/order-v1");
```

Add the links to the representation:

```java
import org.springframework.hateoas.EntityModel;

EntityModel<OrderResponse> model = EntityModel.of(orderResponse);
model.add(help, legacy);
```

The HAL serializer places each link under its respective relation. Metadata without values does not need to be manually assigned empty strings or `null`.

## 9. Relation keys and multiple links sharing a relation

A relation can contain a single link or multiple links. In HAL, multiple links sharing a relation are represented as an array:

```java
Link html = Link.of("/orders/42", "alternate")
        .withType("application/hal+json")
        .withTitle("HAL Order");

Link pdf = Link.of("/orders/42.pdf", "alternate")
        .withType("application/pdf")
        .withTitle("PDF Order");

EntityModel<OrderResponse> model = EntityModel.of(orderResponse, html, pdf);
```

HAL result:

```json
{
  "_links": {
    "alternate": [
      {
        "href": "/orders/42",
        "type": "application/hal+json",
        "title": "HAL Order"
      },
      {
        "href": "/orders/42.pdf",
        "type": "application/pdf",
        "title": "PDF Order"
      }
    ]
  }
}
```

For a single link, Spring HATEOAS defaults to an object rather than a single-element array. HAL allows either form when there is only one link, so clients should handle both objects and arrays.

If you want a single link to always serialize as an array, you can configure `HalConfiguration`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.mediatype.hal.HalConfiguration;

@Configuration
class HalLinkConfiguration {

    @Bean
    HalConfiguration halConfiguration() {
        return new HalConfiguration()
                .withRenderSingleLinks(HalConfiguration.RenderSingleLinks.AS_ARRAY);
    }
}
```

You can also configure this per relation using `withRenderSingleLinksFor(...)`. Only change this policy when clients have an explicit contract regarding the data type; test responses before releasing because changing an object to an array affects how clients parse JSON.

## 10. Internationalizing the `title` JSON property

HAL defines `title` so clients can display a link label. Spring HATEOAS supports loading titles from a resource bundle named `rest-messages`.

Example `src/main/resources/rest-messages.properties`:

```properties
_links.cancel.title=Cancel order
_links.payment.title=Proceed to payment
_links.help.title=View guide
```

When the HAL serializer processes the corresponding relations, the title can be added to the link object:

```json
{
  "_links": {
    "cancel": {
      "href": "/orders/42/cancellation",
      "title": "Cancel order"
    },
    "payment": {
      "href": "/orders/42/payment",
      "title": "Proceed to payment"
    }
  }
}
```

Locale-specific resource bundles can be provided, such as `rest-messages_vi.properties` and `rest-messages_en.properties`, so titles display in the language chosen by the application. `title` is purely a user-facing label; clients must still use the relation to identify link semantics.

## 11. CURIEs and relation names in JSON

For extension relations identified by URIs, Spring HATEOAS can use CURIEs to shorten relation names in `_links`. Then the relation key can be `ex:cancel` instead of the full URI.

HAL example:

```json
{
  "_links": {
    "curies": {
      "name": "ex",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    },
    "ex:cancel": {
      "href": "/orders/42/cancellation",
      "title": "Cancel order"
    }
  }
}
```

`ex:cancel` is the relation key; `href` and `title` are still properties inside the link object. CURIEs only shorten the relation URI and do not change property names of the link object.

## 12. Distinguishing HAL Link properties from HAL-FORMS template properties

HAL and HAL-FORMS have related structures but are not identical. HAL uses `_links` to describe links. HAL-FORMS extends the document with `_templates`, where `method`, `target`, `contentType`, and `properties` describe the request form.

Example:

```json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  },
  "_templates": {
    "cancelOrder": {
      "method": "POST",
      "target": "/orders/42/cancellation",
      "properties": [
        { "name": "reason", "required": true }
      ]
    }
  }
}
```

`href` belongs to the link object in `_links`; `method`, `target`, and `properties` belong to the template in `_templates`. Do not put `method` into a link object expecting the HAL serializer to turn it into an affordance. When actions need to be described, use affordances and a media type that supports them, such as HAL-FORMS.

## 13. Testing JSON properties of a Link

Test the HTTP response with the right media type instead of only calling `ObjectMapper.writeValueAsString(link)` with an arbitrary mapper. MockMvc example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class LinkJsonPropertiesTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void linkMetadataUsesHalPropertyNames() throws Exception {
        mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href",
                        containsString("/orders/42")))
                .andExpect(jsonPath("$._links.help.type").value("text/html"))
                .andExpect(jsonPath("$._links.help.title").value("Order guide"))
                .andExpect(jsonPath("$._links.help.hreflang").value("vi"))
                .andExpect(jsonPath("$._links.self.rel").doesNotExist());
    }
}
```

The example assumes endpoint `/orders/42` returns `EntityModel<OrderResponse>` with the `help` link created using `withType`, `withTitle`, and `withHreflang`. The `self.rel` assertion verifies that the relation is not duplicated inside the link object.

If the API has multiple links sharing a relation, assert the array:

```java
mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.alternate[0].href").exists())
        .andExpect(jsonPath("$._links.alternate[1].type").value("application/pdf"));
```

In addition, test URI templates having `templated: true`, localized titles, CURIE relations, and single-link rendering policies if the application customizes `HalConfiguration`.

## 14. When deeper Jackson customization is needed

For standard HAL, use the `Link` API and Spring HATEOAS's built-in configuration. Only write custom serializers or modify `ObjectMapper` when the application genuinely implements a custom media type or requires a non-standard serialization rule.

Spring HATEOAS supports integrating custom media types through `HypermediaMappingInformation`. Implementations can provide:

- Media types supported by the representation.
- A Jackson module containing serializers/deserializers for `RepresentationModel`, `EntityModel`, `CollectionModel`, and `PagedModel`.
- A `LinkDiscoverer` for clients to find links by relation.
- Additional `ObjectMapper` configuration when special handlers or serializers are needed.

Do not replace HAL's internal `LinkMixin` to rename `href` to `url` or strip metadata arbitrarily. Doing so can make responses incompatible with HAL clients and link discovery tools.

The Jackson module name also depends on the Spring HATEOAS/Jackson version. Versions based on Jackson 2 use `Jackson2HalModule`; newer documentation uses `HalJacksonModule` paired with Jackson 3. Use the module supported by the project's version instead of copying imports from another version.

## 15. Common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Expecting `rel` inside the link object | JSON does not follow HAL structure. | The relation is the key in `_links`. |
| Using `@JsonProperty` to rename `href` to `url` | Links no longer conform to HAL. | Use the standard property or a custom media type. |
| Creating an empty `ObjectMapper` manually | Loses hypermedia serializer configuration. | Use the Jackson converter/mapper configured by Spring HATEOAS. |
| Assuming every `Link` getter appears in HAL | Easy to confuse the Java model with the media type schema. | Check the HAL link object and the serializer/mixin for the version in use. |
| Confusing `type` with `media` | Clients receive metadata with the wrong meaning. | Use `type` for the target resource's media type. |
| Sending a URI template link without `templated` | Clients do not know they must expand the URI. | Create links using Spring HATEOAS's URI template API. |
| Assuming a relation is always an object | Clients break when a relation has multiple links or array rendering policy. | Support both objects and arrays. |
| Putting `method` in a HAL link object | Clients do not receive a standard affordance. | Use affordances and HAL-FORMS when actions need to be described. |
| Only checking Java objects without checking JSON | Fails to catch wrong serializers or media types. | Test HTTP responses using MockMvc with `application/hal+json`. |

## 16. Workflow for working with Link JSON properties

When exposing a link in HAL, follow this sequence:

1. Choose a relation matching the link's semantics.
2. Create a `Link` with `href` using `Link.of(...)` or a Spring HATEOAS link builder.
3. Add required metadata using `withType`, `withTitle`, `withHreflang`, `withName`, `withProfile`, or `withDeprecation`.
4. If the URI has variables, create a URI template so the serializer emits `templated`.
5. Add the link to `RepresentationModel` or `EntityModel`.
6. Ensure HAL Jackson support is configured and responses use the HAL media type.
7. Verify relation keys and properties inside the link object with JSONPath.
8. If multiple links share a relation, test arrays and the single-link rendering policy.
9. Only customize Jackson more deeply when building a custom media type or having serialization requirements outside HAL.

The JSON properties of a link are determined by the media type contract and Spring HATEOAS's Jackson module. When relations are placed at the right `_links` level, and `href` along with metadata are serialized according to the HAL structure, clients can identify links reliably without depending on how Java stores the `Link` value object.

## References

- [Spring HATEOAS – Link API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [Spring HATEOAS – LinkMixin API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/LinkMixin.html)
- [Spring HATEOAS – HAL reference, link rendering](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS – Serialized Form](https://docs.spring.io/spring-hateoas/docs/current/api/serialized-form.html)
- [HAL – Hypertext Application Language specification](https://stateless.group/hal_specification.html)
