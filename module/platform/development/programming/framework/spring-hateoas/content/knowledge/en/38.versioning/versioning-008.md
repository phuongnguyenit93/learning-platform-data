# Sunset Notifications

When an API version is about to be retired, clients need enough time to detect the change, assess its impact, and migrate to a replacement resource or version. If the server simply shuts down an endpoint on a set date without announcing it via the HTTP contract, clients can suddenly receive errors and running workflows break.

HTTP has two important headers for resource lifecycles: `Deprecation` and `Sunset`. `Deprecation` announces that a resource has been or will be marked deprecated. `Sunset` announces when a resource is expected to stop responding. These two pieces of information have different meanings and do not automatically alter endpoint behavior. RFC 9745 defines the `Deprecation` header and `deprecation` relation; RFC 8594 defines the `Sunset` header and `sunset` relation.

In Spring HATEOAS, you can also publish links to migration guides or retirement policies in representations. This lesson explains how to design deprecation and sunset milestones, format headers properly, advertise link relations, integrate with Spring MVC, and test responses with MockMvc. You will also learn how to avoid mistakes like using the same date for both concepts, emitting invalid date formats, treating sunset as a hard guarantee, or shutting down endpoints without a migration plan.

After this lesson, you will be able to:

- Distinguish deprecation and sunset in an API lifecycle.
- Explain the roles of RFC 9745 and RFC 8594.
- Generate the `Deprecation` header in Structured Field Date format.
- Generate the `Sunset` header in HTTP-date format.
- Combine `Deprecation`, `Sunset`, and their corresponding link relations.
- Distinguish links to deprecation documentation, sunset policies, and replacement versions.
- Publish notifications through Spring MVC and Spring HATEOAS.
- Test headers, relations, dates, and content negotiation using MockMvc.
- Design migration schedules and post-sunset response policies.
- Catch issues with notification scope, CORS, caching, and proxies.

## 1. Deprecation and Sunset Address Two Different Points in Time

An API can continue operating after the provider declares it deprecated. Deprecation signals that clients should stop creating new dependencies and start migrating. Sunset is the point at which the resource is expected to become unresponsive.

Consider an orders API with two versions:

~~~text
GET /v1/orders/42
GET /v2/orders/42
~~~

The provider decides to discourage new clients from using `/v1/orders/42` starting January 1, 2027, and expects to retire this resource starting June 30, 2027.

These two milestones must be announced separately:

- Deprecation date: from this point on, the resource is marked deprecated.
- Sunset date: the point at which the resource is expected to stop responding.

Between these two milestones, the old endpoint can continue handling requests as before. Clients can use this window to transition to `/v2/orders/42`.

### 1.1. Comparing the two headers

| Attribute | `Deprecation` | `Sunset` |
|---|---|---|
| Standard | RFC 9745 (Standards Track) | RFC 8594 (Informational) |
| Meaning | The resource is or will be deprecated | The resource is expected to become unresponsive |
| Date format | Structured Field Date | HTTP-date |
| Example | `@1798761600` | `Wed, 30 Jun 2027 23:59:59 GMT` |
| Does it change endpoint behavior? | No | Not directly |
| Nature | Resource lifecycle signal | Retirement time forecast |
| Can advertise additional docs? | Yes, `deprecation` relation | Yes, `sunset` relation |

`Deprecation` is not a date on which the endpoint is guaranteed to be shut down. `Sunset` is also not an absolute commitment that the endpoint will run until that exact moment or be deleted immediately afterward. RFC 8594 states that clients should treat the sunset timestamp as a planning signal.

### 1.2. Deprecation does not mean out of service

RFC 9745 makes clear that marking a resource deprecated does not by itself alter the meaning or functionality of the resource. The server may continue serving requests throughout the deprecation period.

Once the deprecation date passes, clients should not assume behavior will remain unchanged indefinitely beyond that milestone. Read the migration documentation published alongside the announcement to understand what changes may occur and which replacement resource is recommended.

Example:

~~~http
GET /v1/orders/42
~~~

The response can still be:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Deprecation: @1798761600
Sunset: Wed, 30 Jun 2027 23:59:59 GMT
~~~

The client receives normal data alongside resource lifecycle metadata. It can plan migration before the sunset date.

### 1.3. Sunset does not mandate a specific post-retirement status code

RFC 8594 does not require the server to return a specific status code after the sunset time. Depending on policy and actual state, the server may:

- Return `410 Gone` if the resource was removed and the server knows that URI previously existed.
- Return a redirect if a replacement resource exists and redirection is appropriate.
- Return `404 Not Found` if the resource is no longer provided.
- Retire the service in another manner described in the service policy.

Do not infer that the presence of a `Sunset` header guarantees `410 Gone` after that date. Clearly document post-sunset behavior in the migration guide.

## 2. Exact Format of the Deprecation Header

RFC 9745 defines `Deprecation` as an Item Structured Header Field with a Date-typed value per RFC 9651. The syntax uses `@` followed by Unix seconds.

Example:

~~~http
Deprecation: @1798761600
~~~

This value represents January 1, 2027 at 00:00:00 UTC.

Do not use HTTP-date format for this header:

~~~http
Deprecation: Fri, 01 Jan 2027 00:00:00 GMT
~~~

This is not valid RFC 9745 Structured Field Date syntax.

### 2.1. Deprecation date can be in the future or the past

The `Deprecation` header can express a date in the future or in the past:

- Future date: the resource will be marked deprecated at that milestone.
- Past date: the resource was marked deprecated at that milestone.

If a resource is already deprecated, the server keeps sending the original deprecation date. Do not replace it with the current date on every response, because clients need a stable lifecycle milestone.

### 2.2. Converting Instant to a Structured Field Date

In Java, `Instant.getEpochSecond()` yields Unix seconds. You can construct the header value as:

~~~java
static String toDeprecationHeader(Instant deprecationDate) {
    return "@" + deprecationDate.getEpochSecond();
}
~~~

Example:

~~~java
Instant deprecationDate =
    Instant.parse("2027-01-01T00:00:00Z");

String value = toDeprecationHeader(deprecationDate);

// @1798761600
~~~

Imports:

~~~java
import java.time.Instant;
~~~

Do not append `Z`, `UTC`, or date-time strings after the seconds value. Structured Field Date uses the `@epoch-seconds` form.

## 3. Exact Format of the Sunset Header

RFC 8594 defines `Sunset` as an HTTP response header field taking an `HTTP-date` value. Date formatting must follow HTTP-date syntax and use UTC with the `GMT` suffix.

Example:

~~~http
Sunset: Wed, 30 Jun 2027 23:59:59 GMT
~~~

Do not use the following ISO-8601 format:

~~~http
Sunset: 2027-06-30T23:59:59Z
~~~

ISO-8601 works well for many API payloads, but it is not valid HTTP-date syntax for the `Sunset` header.

### 3.1. Formatting Instant to HTTP-date in Java

You can use `DateTimeFormatter` with an English locale and UTC zone:

~~~java
private static final DateTimeFormatter HTTP_DATE =
    DateTimeFormatter
        .ofPattern("EEE, dd MMM yyyy HH:mm:ss 'GMT'", Locale.US)
        .withZone(ZoneOffset.UTC);

static String toSunsetHeader(Instant sunsetDate) {
    return HTTP_DATE.format(sunsetDate);
}
~~~

Imports:

~~~java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
~~~

Example:

~~~java
Instant sunsetDate =
    Instant.parse("2027-06-30T23:59:59Z");

String value = toSunsetHeader(sunsetDate);

// Wed, 30 Jun 2027 23:59:59 GMT
~~~

Use UTC to avoid emitting the same instant under different time zones. Do not use the server's local time without converting to UTC first.

### 3.2. Sunset is an expected signal, not a guarantee

RFC 8594 describes the time when a resource is expected to become unresponsive. Clients should treat this as information to adjust resource usage, but cannot rely on it as an absolute commitment.

When emitting a new header, the Sunset date SHOULD be in the future. If the value is already in the past, clients should assume the resource could become unavailable at any moment.

The sunset date can be adjusted or retracted when operational plans change. Policy documentation should explain how changes to this date are announced.

`Sunset` also does not replace caching headers. `Cache-Control`, `ETag`, and `Last-Modified` govern representation reuse and change detection; `Sunset` governs the availability lifecycle of the resource.

## 4. Combining Deprecation and Sunset Properly

RFC 8594 allows publishing `Sunset` as a standalone retirement signal. RFC 9745 describes combining `Sunset` with `Deprecation` to announce both the deprecation time and the expected end-of-service time.

An important rule: the `Sunset` date must not be earlier than the `Deprecation` date. If Sunset is earlier, lifecycle metadata contradicts itself and clients should ask the provider for clarification.

Valid example:

~~~http
Deprecation: @1798761600
Sunset: Wed, 30 Jun 2027 23:59:59 GMT
~~~

Chronologically invalid example:

~~~http
Deprecation: @1814399999
Sunset: Fri, 01 Jan 2027 00:00:00 GMT
~~~

The sunset date in the second example precedes the deprecation date. Never emit such a configuration.

### 4.1. Validating date ordering before building responses

You can validate this in Java:

~~~java
static void validateLifecycleDates(
        Instant deprecationDate,
        Instant sunsetDate) {

    if (sunsetDate.isBefore(deprecationDate)) {
        throw new IllegalArgumentException(
            "Sunset must not be earlier than Deprecation"
        );
    }
}
~~~

If a sunset date has not been determined yet, do not invent a placeholder date. You can send `Deprecation` along with migration docs first, and add `Sunset` once a retirement schedule is approved.

### 4.2. Do not treat Sunset as a cache expiration date

Do not conflate:

- `Sunset`: when the resource is expected to become unresponsive.
- `Expires`: when a response becomes stale under HTTP caching rules.
- `Cache-Control: max-age`: how long a response may be cached as fresh.

A representation might only be cacheable for a short duration even when the resource is months away from sunset. Conversely, a resource nearing sunset can still return responses with an appropriate cache policy.

## 5. Link Relations for Deprecation and Sunset Documentation

Date headers tell clients only the timeline milestones. So developers can understand reasons, impact, and how to migrate, the server should provide links to relevant documentation.

RFC 9745 defines the `deprecation` relation for documentation about deprecating the resource. RFC 8594 defines the `sunset` relation for resources containing retirement policies, upcoming sunset info, or impact mitigation steps.

Example HTTP `Link` headers:

~~~http
Link: <https://developer.example.com/deprecation/orders-v1>; rel="deprecation"; type="text/html"
Link: <https://developer.example.com/sunset-policy>; rel="sunset"; type="text/html"
~~~

These two links serve different purposes:

| Relation | What the target document should explain |
|---|---|
| `deprecation` | Why the resource is deprecated, affected scope, and migration guide |
| `sunset` | Retirement policy, end-of-service timeline, and impact mitigation |
| `successor-version` | Successor version or replacement resource |

Do not use the `deprecation` relation to point directly to the replacement endpoint if the target is actually the new version. That relation is defined for deprecation documentation. Advertise the replacement version using an appropriate relation such as `successor-version`.

### 5.1. Policy links can be published before a resource is deprecated

A service can advertise `deprecation` or `sunset` links early so clients learn about lifecycle policies, even before `Deprecation` or `Sunset` headers are sent.

Example:

~~~http
Link: <https://developer.example.com/api-lifecycle>; rel="deprecation"; type="text/html"
Link: <https://developer.example.com/sunset-policy>; rel="sunset"; type="text/html"
~~~

These links help clients discover the service's deprecation and sunset policies. They do not imply that every resource is already deprecated or about to be shut down.

### 5.2. Distinguishing links in HTTP headers from links in HAL bodies

Spring HATEOAS can include links in HAL representations:

~~~json
{
  "_links": {
    "self": {
      "href": "/v1/orders/42"
    },
    "deprecation": {
      "href": "/docs/deprecations/orders-v1"
    },
    "sunset": {
      "href": "/docs/sunset-policy"
    },
    "successor-version": {
      "href": "/v2/orders/42"
    }
  }
}
~~~

These are links in the representation body. RFC 9745 and RFC 8594 also permit publishing documentation via HTTP `Link` response headers. Both approaches can complement each other; keep URIs and relation meanings consistent.

## 6. Creating Link Relations with Spring HATEOAS

Spring HATEOAS provides `LinkRelation.of(String)` to create relations and `Link.of(...)` to create links.

Example:

~~~java
Link deprecation = Link.of(
    "/docs/deprecations/orders-v1",
    LinkRelation.of("deprecation")
);

Link sunset = Link.of(
    "/docs/sunset-policy",
    LinkRelation.of("sunset")
);

Link successor = Link.of(
    "/v2/orders/42",
    IanaLinkRelations.SUCCESSOR_VERSION
);
~~~

Imports:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
~~~

They can be added to a representation:

~~~java
EntityModel<OrderRepresentation> model =
    EntityModel.of(orderRepresentation);

model.add(deprecation, sunset, successor);
~~~

Additional import:

~~~java
import org.springframework.hateoas.EntityModel;
~~~

In the current Spring HATEOAS Javadoc, `IanaLinkRelations` does not provide dedicated constants for `deprecation` and `sunset`. Create these standard registered relations using `LinkRelation.of(...)`. Do not invent extension relation URIs for names already defined in the IANA registry.

### 6.1. Replacement links must point to semantically equivalent resources

If the old endpoint is:

~~~text
GET /v1/orders/42
~~~

and the new endpoint is:

~~~text
GET /v2/orders/42
~~~

the `successor-version` link should point to the new resource representing the same order. Do not point merely to the API home page or collection if the client needs a specific item resource to continue a workflow.

If the new version changes the data model or requires different operations, the migration documentation must describe the conversion steps rather than assuming clients can swap URIs directly.

### 6.2. The deprecation property on a HAL Link

Spring HATEOAS also provides `Link.withDeprecation(String)` to attach a deprecation documentation URI directly to a link. When serialized as HAL, the `deprecation` property resides inside the Link Object:

~~~java
Link legacySelf = Link.of("/v1/orders/42")
    .withSelfRel()
    .withDeprecation(
        "https://developer.example.com/deprecation/orders-v1"
    );
~~~

The HAL representation can contain:

~~~json
{
  "_links": {
    "self": {
      "href": "/v1/orders/42",
      "deprecation": "https://developer.example.com/deprecation/orders-v1"
    }
  }
}
~~~

This property is a URI pointing to deprecation information for that specific link. It does not hold a deprecation date and does not replace the `Deprecation` response header. HAL clients can emit warnings when following a link with this property and surface the documentation URI to client maintainers.

Distinguish the three structures:

| Structure | Location | Role |
|---|---|---|
| `Deprecation` | HTTP response header | Announces the date the resource was or will be marked deprecated |
| `deprecation` relation | HTTP `Link` header or HAL `_links` | Links to deprecation documentation for the context |
| `deprecation` property | Inside a HAL Link Object | Indicates that specific link will be removed and provides a documentation URI |

Example test for the property on a link:

~~~java
.andExpect(jsonPath(
    "$._links.self.deprecation"
).value("https://developer.example.com/deprecation/orders-v1"));
~~~

Only attach this property to links that are actually slated for removal. If the entire resource is marked deprecated, publish headers and documentation at the resource level per API policy.

## 7. Attaching Sunset Notifications to Spring MVC Responses

In Spring MVC, `ResponseEntity` lets you return the body, status, and headers in the same response. You can build `Deprecation` and `Sunset` headers from configured timestamps.

Example controller:

~~~java
@RestController
@RequestMapping("/v1/orders")
class LegacyOrderController {

    private static final DateTimeFormatter HTTP_DATE =
        DateTimeFormatter
            .ofPattern("EEE, dd MMM yyyy HH:mm:ss 'GMT'", Locale.US)
            .withZone(ZoneOffset.UTC);

    private final OrderService orderService;

    LegacyOrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    ResponseEntity<EntityModel<OrderRepresentation>> getOrder(
            @PathVariable UUID id) {

        Instant deprecationDate =
            Instant.parse("2027-01-01T00:00:00Z");

        Instant sunsetDate =
            Instant.parse("2027-06-30T23:59:59Z");

        validateLifecycleDates(deprecationDate, sunsetDate);

        OrderRepresentation representation =
            orderService.getRepresentation(id);

        EntityModel<OrderRepresentation> model =
            EntityModel.of(
                representation,
                Link.of("/v1/orders/" + id, IanaLinkRelations.SELF),
                Link.of(
                    "/v2/orders/" + id,
                    IanaLinkRelations.SUCCESSOR_VERSION
                ),
                Link.of(
                    "/docs/deprecations/orders-v1",
                    LinkRelation.of("deprecation")
                ),
                Link.of(
                    "/docs/sunset-policy",
                    LinkRelation.of("sunset")
                )
            );

        return ResponseEntity.ok()
            .header(
                "Deprecation",
                "@" + deprecationDate.getEpochSecond()
            )
            .header(
                "Sunset",
                HTTP_DATE.format(sunsetDate)
            )
            .header(
                "Link",
                "<https://developer.example.com/deprecation/orders-v1>; rel=\"deprecation\"; type=\"text/html\", " +
                "<https://developer.example.com/sunset-policy>; rel=\"sunset\"; type=\"text/html\""
            )
            .body(model);
    }

    static void validateLifecycleDates(
            Instant deprecationDate,
            Instant sunsetDate) {

        if (sunsetDate.isBefore(deprecationDate)) {
            throw new IllegalArgumentException(
                "Sunset must not be earlier than Deprecation"
            );
        }
    }
}
~~~

Key imports:

~~~java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
~~~

This example illustrates a legacy endpoint returning a representation and lifecycle notifications. In a real application, deprecation and sunset dates should be read from version management configuration or centralized metadata instead of being repeated in every controller.

### 7.1. Avoid hard-coding dates across multiple endpoints

If an API version spans many resources, hard-coding dates in each controller easily leads to inconsistent notifications. You can create a shared lifecycle configuration:

~~~java
public record ApiLifecycle(
    Instant deprecationDate,
    Instant sunsetDate,
    URI deprecationDocumentation,
    URI sunsetPolicy,
    URI successor
) {}
~~~

Import:

~~~java
import java.net.URI;
~~~

A service or component can read this configuration and supply headers/links to controllers. Ensure the configuration is validated on application startup, especially the rule that Sunset is not earlier than Deprecation.

### 7.2. Using ResponseBodyAdvice or interceptors when applying broadly

If many endpoints belong to a deprecated version, consider a shared mechanism such as:

- A helper constructing lifecycle headers and links.
- A controller advice or response advice suited to the response type.
- An interceptor or filter applying headers according to route policies.

Do not attach deprecation/sunset headers globally to the entire application if only one version or group of resources is affected. The scope must be clearly bounded by route or resource.

## 8. Testing Notifications with MockMvc

Tests should verify header syntax, timestamps, link relations, and representations.

Example:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class LegacyOrderLifecycleTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderTestFixture fixture;

    UUID orderId;

    @BeforeEach
    void setUp() {
        orderId = fixture.createOrder();
    }

    @Test
    void publishesDeprecationAndSunsetInformation() throws Exception {

        mvc.perform(get("/v1/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Deprecation",
                "@1798761600"
            ))
            .andExpect(header().string(
                "Sunset",
                "Wed, 30 Jun 2027 23:59:59 GMT"
            ))
            .andExpect(header().string(
                "Link",
                allOf(
                    containsString("rel=\"deprecation\""),
                    containsString("rel=\"sunset\"")
                )
            ))
            .andExpect(jsonPath(
                "$._links.deprecation.href"
            ).value("/docs/deprecations/orders-v1"))
            .andExpect(jsonPath(
                "$._links.sunset.href"
            ).value("/docs/sunset-policy"))
            .andExpect(jsonPath(
                "$._links['successor-version'].href"
            ).value("/v2/orders/" + orderId));
    }
}
~~~

Imports:

~~~java
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.allOf;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

`OrderTestFixture` is a test-suite helper: `createOrder()` creates and persists an order so the endpoint has data to return, then returns its ID. Replace helper names and data seeding with your application's actual fixtures.

### 8.1. Checking that the Deprecation header uses Structured Field Date syntax

Do not check only that the header exists. Verify that the value has the `@epoch-seconds` format and matches the configured date.

Example:

~~~java
.andExpect(header().string("Deprecation", "@1798761600"));
~~~

If the server returns `Fri, 01 Jan 2027 00:00:00 GMT` or `2027-01-01T00:00:00Z`, the test must fail because those are not valid RFC 9745 syntax.

### 8.2. Checking that Sunset is an HTTP-date

Example:

~~~java
.andExpect(header().string(
    "Sunset",
    "Wed, 30 Jun 2027 23:59:59 GMT"
));
~~~

This test catches timezone errors, locale issues, missing `GMT` suffixes, or using ISO-8601 instead of HTTP-date.

### 8.3. Checking that Sunset is not earlier than Deprecation

You can test this rule in a unit test for lifecycle configuration:

~~~java
@Test
void rejectsSunsetBeforeDeprecation() {

    Instant deprecation =
        Instant.parse("2027-06-01T00:00:00Z");

    Instant sunset =
        Instant.parse("2027-05-01T00:00:00Z");

    assertThatThrownBy(() ->
        LegacyOrderController.validateLifecycleDates(deprecation, sunset)
    ).isInstanceOf(IllegalArgumentException.class);
}
~~~

Import:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
~~~

This is a configuration test, not an HTTP response test. Have both: unit tests protecting date rules and integration tests verifying actual headers.

### 8.4. Checking link relations in the HAL body

With Spring HATEOAS, you can verify the relations:

~~~java
.andExpect(jsonPath("$._links.deprecation.href").exists())
.andExpect(jsonPath("$._links.sunset.href").exists())
.andExpect(jsonPath("$._links['successor-version'].href").exists());
~~~

Do not assume clients read only HTTP `Link` headers or only HAL bodies. If the API publishes both, keep URIs and semantics consistent.

## 9. Migration Policy and Notification Schedule

A deprecation notice is useful when paired with an actionable migration plan. Sending headers without replacement documentation leaves clients knowing an endpoint is retiring without knowing what to do next.

A practical process can include these stages:

| Stage | Published information | Actions needed |
|---|---|---|
| Preparation | Deprecation and sunset policy | Finalize replacement version, documentation, and tests |
| Advance notice | Link relations to documentation | Inform clients of policy and migration path |
| Marked deprecated | `Deprecation` header | Discourage new integrations, track clients |
| Transition window | `Deprecation`, `Sunset`, and successor links | Support migration, measure remaining legacy API traffic |
| Before sunset | Reiterate retirement milestone and support | Confirm clients have migrated |
| After sunset | Endpoint behavior per policy | Return appropriate status/redirect and preserve historical docs |

The interval between deprecation and sunset depends on impact severity, number of clients, consumer release cycles, and capacity for parallel support.

### 9.1. What should deprecation documentation contain?

A documentation page linked via the `deprecation` relation should explain:

- Which resource or resource group is deprecated.
- Deprecation date and scope.
- Reason for the change.
- Replacement API or resource.
- Differences in URI, HTTP method, media types, and payloads.
- Migration steps and request/response examples.
- Required changes to authentication, pagination, or error handling.
- Support channels and retirement schedule.

### 9.2. What should sunset policy documentation contain?

Documentation linked via the `sunset` relation should explain:

- Policy determining which resources will be sunset.
- How sunset dates are published or updated.
- Expected behavior after the sunset date.
- Whether there will be a redirect, `410 Gone`, or another behavior.
- Process for requesting extensions or exceptions, if any.
- How clients can verify their migration succeeded.

Do not include sensitive data or internal operational details in public documentation if clients do not need to know them.

### 9.3. Monitoring client usage

During the deprecation period, the provider should monitor:

- Requests still arriving at the legacy API version.
- Which clients or API keys are still calling it.
- Which legacy endpoints have high traffic.
- Error rates when clients try the new version.
- Dependencies or webhooks still pointing to old URIs.

Sanitized metrics and logs (with sensitive data stripped) can inform sunset decisions. Never assume every client has received or acted on notification headers simply because they were sent.

## 10. Scope of Notifications

By default, `Deprecation` and `Sunset` headers apply to the resource identified by the response carrying those headers. Do not assume a header on one endpoint automatically applies to the entire API.

Example:

~~~http
GET /v1/orders/42
Deprecation: @1798761600
~~~

Under standard semantics, this notification applies to the resource in the response context. If the provider wants it to represent the entire `v1` version, the policy must explicitly describe that broader scope and be published where clients can discover it.

An API entry point or profile page can link to the policy documentation:

~~~http
Link: <https://developer.example.com/api-lifecycle/v1>; rel="deprecation"; type="text/html"
~~~

Clients unaware of the broader-scope convention will still interpret the header per standard semantics: the resource returning the response has been marked deprecated.

### 10.1. Keep notifications consistent across proxies and gateways

If the API runs behind an API gateway, reverse proxy, or CDN, verify whether those components preserve `Deprecation`, `Sunset`, and `Link` headers.

Some gateway configurations strip headers not in an allowlist. When that happens, clients calling the backend directly see the notifications, while clients calling through the public gateway do not.

Test along the real path clients use, not only in controller unit tests.

### 10.2. CORS and JavaScript clients

For browser-based clients calling a cross-origin API, JavaScript cannot read all response headers by default. If clients need to read `Deprecation` or `Sunset`, the CORS policy must expose those headers:

~~~http
Access-Control-Expose-Headers: Deprecation, Sunset, Link
~~~

Example Spring MVC configuration:

~~~java
@Configuration
class CorsConfiguration implements WebMvcConfigurer {

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/**")
            .allowedOrigins("https://app.example.com")
            .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .exposedHeaders("Deprecation", "Sunset", "Link");
    }
}
~~~

Imports:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;
~~~

Exposing headers alone does not replace CORS configuration for origins, methods, and credentials. Keep the allowed origins list appropriate for your application.

## 11. Common Pitfalls

| Pitfall | Consequence | How to fix |
|---|---|---|
| Treating deprecation as the endpoint shutdown date | Clients misunderstand the lifecycle | Separate deprecation and sunset dates |
| Using HTTP-date for `Deprecation` | Header violates RFC 9745 syntax | Use Structured Field Date `@epoch-seconds` format |
| Using ISO-8601 for `Sunset` | Header violates HTTP-date syntax | Use HTTP-date in GMT |
| Setting Sunset earlier than Deprecation | Contradictory lifecycle milestones | Validate chronological ordering |
| Treating Sunset as an absolute guarantee | Clients may plan around false assumptions | Document it as an expected signal |
| Assuming Sunset requires returning `410 Gone` | Clients rely on an unguaranteed status code | Document post-sunset behavior in policy |
| Using the `deprecation` relation to point to the new endpoint | Clients misinterpret the target | Use `successor-version` for the replacement version |
| Lacking migration documentation | Clients know the old API is retiring but not how to migrate | Publish deprecation documentation |
| Applying headers globally to the whole application | Unrelated resources are falsely marked | Scope headers by resource or version |
| Hard-coding dates in each controller | Endpoints emit inconsistent dates | Centralize lifecycle metadata management |
| Gateway strips headers | Clients never receive notifications | Test responses through the gateway |
| Browser cannot read headers | JavaScript clients miss deprecation signals | Expose headers via CORS |
| Using Sunset as cache expiration | Incorrect caching policy | Manage caching and lifecycle separately |

## 12. Pre-Release Notification Review Checklist

### Semantics and dates

- [ ] Deprecated resource or resource group is clearly identified.
- [ ] `Deprecation` date accurately reflects the deprecation milestone.
- [ ] `Deprecation` header uses Structured Field Date `@epoch-seconds` syntax.
- [ ] `Sunset` header uses HTTP-date with `GMT`.
- [ ] `Sunset` date is not earlier than the `Deprecation` date.
- [ ] No placeholder sunset date is published before retirement schedule is finalized.
- [ ] Documentation clarifies that `Sunset` is an expected time, not a guarantee.

### Hypermedia and documentation

- [ ] `deprecation` relation points to deprecation documentation.
- [ ] `sunset` relation points to the sunset policy.
- [ ] `successor-version` relation points to the appropriate replacement resource.
- [ ] URIs in HTTP `Link` headers and HAL bodies are consistent.
- [ ] Migration guide includes request/response examples and differences to handle.

### Implementation and testing

- [ ] Controller or lifecycle component emits the expected headers.
- [ ] Tests verify date syntax and values.
- [ ] Tests verify `Deprecation`/`Sunset` chronological order.
- [ ] Tests cover link relations and response bodies.
- [ ] Gateways and CDNs preserve required headers.
- [ ] CORS exposes headers if browser clients need to read them.
- [ ] Metrics can identify clients still calling the old API.
- [ ] Post-sunset behavior has been documented.

## 13. Conclusion

Deprecation and sunset notifications give clients time to migrate before an old API stops responding. `Deprecation` per RFC 9745 indicates when a resource is or will be marked deprecated using Structured Field Date `@epoch-seconds` syntax. `Sunset` per RFC 8594 announces when a resource is expected to become unresponsive using HTTP-date. When both are present, Sunset must not be earlier than Deprecation.

In Spring HATEOAS, you can publish deprecation documentation, sunset policies, and successor versions using the corresponding link relations. Spring MVC can return these headers via `ResponseEntity`, and MockMvc verifies syntax, dates, links, and response behavior. Useful notifications must be paired with migration guides, clear scope, post-sunset policies, and visibility into clients still using older versions. That turns retirement into a predictable part of the API contract rather than a sudden endpoint shutdown.

## References

- [RFC 9745 — The Deprecation HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9745.html): Structured Field Date syntax, `deprecation` relation, and relationship between Deprecation and Sunset.
- [RFC 8594 — The Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594.html): `Sunset` header, HTTP-date format, `sunset` relation, scope, and advisory nature.
- [RFC 9651 — Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc9651.html): Date type used by the `Deprecation` header.
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html): HTTP `Link` header syntax and link relations.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/responseentity.html): building responses with status, headers, and body.
- [Spring HATEOAS API — Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html): `withDeprecation(String)`, `getDeprecation()`, and constructing links.
- [Spring HATEOAS API — LinkRelation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html): creating relations via `LinkRelation.of(String)`.
- [Spring HATEOAS — IanaLinkRelations API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html): standard relations exposed as constants by Spring HATEOAS.
- [JSON Hypertext Application Language (HAL), Internet-Draft](https://datatracker.ietf.org/doc/html/draft-kelly-json-hal): optional `deprecation` property on HAL Link Objects (Internet-Draft document, not an RFC).
