# Versioning in Profiles

In a hypermedia API, a **profile** describes the semantics of a resource type: what its properties mean, which relations are advertised, and what state transitions clients can discover. As semantics evolve over time, profiles also need to be versioned so clients know which contract they are reading.

ALPS (*Application-Level Profile Semantics*) includes a `version` field at the profile level. Spring HATEOAS represents an ALPS profile using `Alps` and lets you publish profiles via the `application/alps+json` media type. In addition to version metadata, an API can identify each profile by URI and advertise that URI using the `profile` relation per RFC 6906.

This lesson belongs to the **Versioning** chapter in the **SPRING_HATEOAS** module, focusing on the meaning of versions in ALPS profiles, how to structure profile URIs, distinguishing profile versions from API versions and media type versions, compatible change strategies, how clients discover profiles, and how to test profile versions.

After this lesson, you will be able to:

- Explain profiles and the role of ALPS in hypermedia APIs.
- Read the `version` field in an ALPS document.
- Create a versioned ALPS profile with Spring HATEOAS.
- Advertise a profile URI using the `profile` relation.
- Distinguish the `profile` relation from the `profile` attribute on a link.
- Design stable or versioned profile URIs.
- Distinguish profile versions, resource/API versions, and media type versions.
- Evaluate profile changes for compatibility.
- Help clients discover, cache, and test the correct profile version.

## 1. Profiles Describe Resource Semantics

A media type such as `application/hal+json` indicates that the JSON structure follows HAL: links are in `_links`, and embedded resources are in `_embedded`. However, knowing only the HAL media type is not enough to understand the business meaning of each field or relation.

A profile supplies that semantics. For example, an order resource profile can describe:

- `status` is the business status of the order.
- `total` is the total amount due.
- `customer` is the relation to the order's customer.
- `cancel` is the transition requesting order cancellation.
- `payment` is the transition initiating payment when the order is awaiting payment.

ALPS describes semantic descriptors and transitions at the application level. It does not replace HAL, JSON Schema, or validation documentation. HAL carries the representation; ALPS explains the semantics of the representation and the transitions defined by the profile.

## 2. The version Field in an ALPS Profile

An ALPS document has a `version` field at the profile level. A JSON document might look like:

```json
{
  "alps": {
    "version": "1.0",
    "doc": {
      "format": "text",
      "value": "Profile describing the semantics of the Order resource."
    },
    "descriptor": [
      {
        "id": "order-status",
        "name": "status",
        "type": "SEMANTIC"
      },
      {
        "id": "cancel-order",
        "name": "cancel",
        "type": "UNSAFE",
        "rt": "#order"
      }
    ]
  }
}
```

`version` is metadata for the profile document. It tells clients and human readers which version of the semantics the document describes. Values are typically strings like `1.0`, `1.1`, or `2.0`.

ALPS does not enforce a single semantic versioning policy for this value. The API organization must define its own conventions: which changes bump the minor version, which changes bump the major version, and which profile URI corresponds to each version.

The `version` field does not automatically select a controller, change a route, alter response schemas, or force the server to reject clients using older versions. It is descriptive metadata for the profile. The mechanism for serving a particular profile version must be designed separately using URIs, content negotiation, or the API's compatibility policy.

## 3. Creating a Versioned ALPS Profile with Spring HATEOAS

Spring HATEOAS provides `Alps` and builders for creating profiles. You can set the version before adding descriptors:

```java
import java.util.List;

import org.springframework.hateoas.mediatype.alps.Alps;
import org.springframework.hateoas.mediatype.alps.Descriptor;
import org.springframework.hateoas.mediatype.alps.Type;

Alps orderProfile = Alps.alps()
        .version("1.0")
        .descriptor(List.of(
                Descriptor.builder()
                        .id("order")
                        .descriptor(List.of(
                                Descriptor.builder()
                                        .id("order-status")
                                        .name("status")
                                        .type(Type.SEMANTIC)
                                        .build(),
                                Descriptor.builder()
                                        .id("order-total")
                                        .name("total")
                                        .type(Type.SEMANTIC)
                                        .build()))
                        .build(),
                Descriptor.builder()
                        .id("cancel-order")
                        .name("cancel")
                        .type(Type.UNSAFE)
                        .rt("#order")
                        .build()))
        .build();
```

This example creates a profile with version `1.0`, describing the `order` resource, two semantic descriptors `status` and `total`, and the `cancel` transition. When serialized with the ALPS media type, the version is placed in the profile document's metadata.

You can return the profile from a controller:

```java
import org.springframework.hateoas.mediatype.alps.Alps;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderProfileController {

    private final Alps orderProfile;

    OrderProfileController(Alps orderProfile) {
        this.orderProfile = orderProfile;
    }

    @GetMapping(
            value = "/profiles/orders/1.0",
            produces = "application/alps+json")
    Alps orderProfileV1() {
        return orderProfile;
    }
}
```

In an application, construct the profile via a testable bean or factory instead of assembling all descriptors inline inside the controller. The endpoint must return `application/alps+json`; if serving multiple versions, each URI must return the profile matching its advertised version.

## 4. Profile Version and Profile Identifier URIs

A profile needs a URI identifier so resources can link to the semantics document. There are two common approaches:

| Strategy | Example | When appropriate |
|---|---|---|
| Stable URI | `/profiles/orders` | The profile always describes current semantics; clients follow the URI to fetch the latest document. |
| Versioned URI | `/profiles/orders/1.0`, `/profiles/orders/2.0` | Clients need to reference an exact profile revision and compare generations of semantics. |

A stable URI is convenient for discovery, though the content at that URI may change over time. If clients need to reproduce or cache a fixed contract, versioned URIs make the profile document unambiguous.

A versioned URI is not required to contain the exact string of the `version` field, though consistency helps humans recognize it easily. For example, `/profiles/orders/2.0` should return an ALPS document with `version: "2.0"`. If the URI and metadata disagree, clients and operators will struggle to tell which profile is actually being served.

Do not create a new URI for every typo fix or descriptor addition that does not affect existing semantics. Use a compatibility policy to decide which changes require a new version.

## 5. Advertising Profiles with the profile Relation

RFC 6906 defines the `profile` relation to link a resource to a document describing the profile that applies to that resource. With HAL, an API can advertise a `profile` link:

```json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "profile": {
      "href": "/profiles/orders/1.0"
    }
  },
  "id": 42,
  "status": "PENDING",
  "total": 125000
}
```

Clients follow the `profile` relation to fetch the ALPS document. The profile URI points to the semantics description, while the URI in `self` points to the order resource itself.

In Spring HATEOAS, you can add a profile link like any regular link:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

Link profile = Link.of("/profiles/orders/1.0").withRel("profile");

EntityModel<OrderResponse> model = EntityModel.of(orderResponse, profile);
```

You can specify the standard `profile` relation using an IANA constant if your version of Spring HATEOAS provides one; using the string `"profile"` also expresses the relation clearly in examples.

## 6. Distinguishing the profile Relation from the Link profile Property

A HAL link object also has a metadata property named `profile`. It is not the same as the `profile` relation key inside `_links`.

**The `profile` relation:** a link whose relation is `profile`, pointing to a document describing the profile.

**The `profile` property of a link object:** metadata on another link indicating which profile applies to the target resource of that link.

Example:

```json
{
  "_links": {
    "profile": {
      "href": "/profiles/orders/1.0"
    },
    "self": {
      "href": "/orders/42",
      "profile": "/profiles/orders/1.0"
    }
  }
}
```

In this example, `_links.profile.href` is the link leading to the profile document. The `profile` property inside the `self` link describes the profile of the resource that `self.href` points to.

Spring HATEOAS `Link` supports profile metadata:

```java
Link self = Link.of("/orders/42")
        .withSelfRel()
        .withProfile("/profiles/orders/1.0");
```

When using `withProfile(...)`, the profile is attached as metadata on the link object. It does not automatically add a separate `profile` relation under `_links`. If clients need to discover the profile document via a relation, add the `profile` link explicitly.

## 7. Discovering Profiles from the API Root

A client can start at the API root and follow links to resources and profiles instead of constructing URLs manually:

```json
{
  "_links": {
    "orders": {
      "href": "/orders"
    },
    "profile": {
      "href": "/profile"
    }
  }
}
```

The profile root can provide links to specific profiles:

```json
{
  "_links": {
    "self": { "href": "/profile" },
    "orders": { "href": "/profiles/orders/1.0" },
    "customers": { "href": "/profiles/customers/1.0" }
  }
}
```

With Spring Data REST, the profile endpoint and profile links are provided by the framework for exported repository resources. With custom controllers, the application needs to explicitly add profile links or build a profile root if you want clients to discover them using the same convention.

Clients should obtain profile URIs from relations in responses. Example URIs in this document only illustrate structure; hosts, context paths, and prefixes may differ across environments.

## 8. Profile Version Is Not API Version

Profile versions and API versions solve two related but distinct problems:

| Concept | Description | Example |
|---|---|---|
| Profile version | Version of the semantics document for resources and transitions | ALPS `version: "2.0"`. |
| API/resource version | Version of the endpoint or representation contract served by the server | `/api/v2/orders/42`. |
| Media type version | Version expressed in an API-defined media type | `application/vnd.example.order-v2+json`. |
| HAL version/format | Hypermedia structure parsed by the client | `application/hal+json`. |

An `/api/v2/orders` API may use the `orders/2.0` profile, but there is no mandatory rule that the two version numbers must match. An API can keep the `/orders` route while publishing a new profile if semantics evolve under a compatible policy.

Conversely, a single profile can describe semantics shared across multiple endpoints or multiple media types. Do not change the profile version just because the server changes its host, port, or route while the semantics remain unchanged.

## 9. Profile Version Is Not the Version of the HAL Media Type

`application/hal+json` defines how links and embedded resources are structured. An ALPS profile defines the semantics of a resource. The two concepts are independent:

- The server can keep the HAL media type while upgrading the profile from `1.0` to `2.0`.
- The server can update the profile document without changing the HAL JSON structure.
- The server can deliver the same semantics over a different media type if the contract allows.

Do not invent `version` or `profile` parameters on `Content-Type` and expect every client and intermediary to understand the same convention. Only use media type parameters when the format or API contract explicitly defines how to negotiate and handle them.

If you need to distinguish representation versions via content negotiation, define clear media types and `Accept`/`Content-Type` rules, and test that the server selects the right representation. A profile link can still be used to describe the semantics of the selected representation.

## 10. When Should You Increment the Profile Version?

Profile versions should reflect semantic changes that clients depend on, not every internal server change.

| Change | Typical impact | Version direction |
|---|---|---|
| Fixing typos in `doc` | Semantics unchanged | Can keep the same version. |
| Adding a new optional descriptor | Older clients can ignore it if they do not depend on it | Minor version per policy. |
| Adding a new relation while keeping old ones | Usually compatible if clients ignore unknown relations | Minor version per policy. |
| Changing the meaning of an existing descriptor | Clients may misinterpret data | New major version. |
| Removing a relation/descriptor used by clients | Older clients may break | New major version or deprecation period. |
| Changing a transition from `SAFE` to `UNSAFE` | Changes how clients are allowed to invoke it | New major version and migration guide. |
| Changing required inputs or action semantics | Older clients may fail to send valid requests | New major version. |

ALPS does not mandate this compatibility matrix. It is an API governance policy that the development team needs to publish. The essential rule is never to alter the semantics of an existing descriptor while keeping the same profile version if clients could misread the contract.

## 11. Stable URI vs. Immutable Versioned URI Strategies

You can choose between two main strategies:

**Stable URI pointing to the latest profile**

```text
/profiles/orders
```

Clients always retrieve the latest profile at this URI. This is simple for discovery, though the profile content can change. If clients cache for a long time or need to reproduce a specific version, use `ETag`/`Last-Modified` and clear compatibility rules.

**Separate URI per version**

```text
/profiles/orders/1.0
/profiles/orders/1.1
/profiles/orders/2.0
```

The URI of a released profile should keep its content stable. When incompatible semantic changes occur, create a new profile URI and keep serving the old profile during migration. This works well for clients that pin profile versions and for historical documentation.

An API can combine both: `/profiles/orders` points to the latest profile or links to the current version, while versioned URIs preserve each published profile. Documentation should state clearly whether the stable URI's content can change or is merely an alias.

## 12. Managing Compatibility Across Profile Versions

When releasing `2.0`, do not just update the version string in JSON. Identify semantic changes and a client transition path:

1. List the descriptors, relations, and transitions of the current profile.
2. Classify each change as compatible or breaking.
3. Create the new profile with a consistent URI and `version` field.
4. Keep the old profile available during the client transition period if possible.
5. Document replaced relations/descriptors and how to move to the new descriptors.
6. Update workflow documentation, request/response examples, and contract tests.
7. Monitor clients still using the old profile before retiring support.

Do not delete an old profile simply because the server has released a new version. A profile URI may be stored long-term in client configs or integration docs. If support must end, announce the deadline, replacement URI, and response behavior once the old profile is retired.

## 13. Caching Profile Documents

Profile documents change less frequently than resource data and can be cached. For immutable versioned URIs, long-lived caching can be appropriate. For a stable URI pointing to the latest profile, use validators like `ETag` or `Last-Modified` so clients can check whether content has changed.

Example headers:

```http
HTTP/1.1 200 OK
Content-Type: application/alps+json
ETag: "orders-profile-2.0"
Cache-Control: public, max-age=3600
```

Clients can send `If-None-Match` to check whether the profile document has changed. If a versioned profile is immutable, its ETag can stay stable for that content; if a profile URI points to latest, the validator must change whenever the profile changes.

Do not reuse the same ETag for two different profile contents. If a profile depends on tenant or user permissions, cache policies must reflect that; public, non-sensitive profiles are much easier to cache than personalized ones.

## 14. How Do Clients Consume Profile Versions?

Clients should process profiles in sequence:

1. Call the API root or resource entry point.
2. Locate the `profile` relation and extract `href` from the response.
3. Fetch the profile URI with `Accept: application/alps+json`.
4. Read `alps.version` and the descriptors.
5. Check whether the profile version is in the set of versions supported by the client.
6. If supported, proceed using the described relations and transitions.
7. If unsupported, use a safe fallback, report incompatibility, or select another endpoint/profile version per the contract.

Example pseudo-code:

```javascript
async function loadOrderProfile(orderDocument) {
  const profileHref = orderDocument?._links?.profile?.href;
  if (!profileHref) {
    throw new Error("Order resource does not advertise a profile");
  }

  const response = await fetch(profileHref, {
    headers: { Accept: "application/alps+json" }
  });

  if (!response.ok) {
    throw new Error(`Cannot load profile: HTTP ${response.status}`);
  }

  const document = await response.json();
  const version = document?.alps?.version;

  if (!["1.0", "1.1"].includes(version)) {
    throw new Error(`Unsupported order profile version: ${version}`);
  }

  return document.alps;
}
```

This example client supports `1.0` and `1.1`; the version list is client policy, not a restriction imposed by ALPS. A client should not assume an unknown version is compatible simply because the JSON parses without errors.

## 15. Testing Profile Versions with MockMvc

Tests should verify that the resource advertises the expected profile URI and that the profile endpoint returns the right version:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderProfileVersionTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void orderResourceAdvertisesVersionedProfile() throws Exception {
        mockMvc.perform(get("/orders/42").accept("application/hal+json"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.profile.href")
                        .value(endsWith("/profiles/orders/1.0")));
    }

    @Test
    void profileDocumentDeclaresItsVersion() throws Exception {
        mockMvc.perform(get("/profiles/orders/1.0")
                        .accept("application/alps+json"))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.valueOf("application/alps+json")))
                .andExpect(jsonPath("$.alps.version").value("1.0"));
    }
}
```

The test assumes `/orders/42` advertises a profile link with version `1.0` and `/profiles/orders/1.0` returns the ALPS document. If your application uses a different root object or JSON serializer, adjust the JSONPath to match the actual ALPS representation while still asserting the version field.

## 16. Testing Compatibility Between Two Profile Versions

When both `1.0` and `2.0` exist, verify both URIs and their key descriptors:

```java
@Test
void oldProfileRemainsAvailableDuringMigration() throws Exception {
    mockMvc.perform(get("/profiles/orders/1.0")
                    .accept("application/alps+json"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.alps.version").value("1.0"))
            .andExpect(jsonPath("$.alps.descriptor[?(@.id == 'cancel-order')]")
                    .exists());
}

@Test
void newProfileDeclaresNewSemantics() throws Exception {
    mockMvc.perform(get("/profiles/orders/2.0")
                    .accept("application/alps+json"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.alps.version").value("2.0"))
            .andExpect(jsonPath("$.alps.descriptor[?(@.id == 'request-refund')]")
                    .exists());
}
```

These descriptor assertions illustrate a semantic change. Real tests should verify the descriptors and transitions that clients actually rely on, rather than checking only the version string. If profile `2.0` changes or removes the `cancel` transition, migration docs should explain the replacement behavior.

## 17. Deprecation of Old Profile Versions

When retiring an old profile, follow a clear roadmap:

- Continue serving the old profile during the transition period.
- Document the new version and semantic differences.
- Publish a link to migration docs or the replacement profile.
- State the planned end-of-support date.
- Monitor usage of the old profile before removing it.

You can advertise a `deprecation` link in the resource or inside the profile document pointing to migration instructions. Deprecation metadata is a signal for clients; it does not automatically disable the old endpoint or profile.

Example resource with links to the current profile and migration guide:

```json
{
  "_links": {
    "profile": {
      "href": "/profiles/orders/2.0"
    },
    "old-profile-migration": {
      "href": "/docs/migrations/orders-profile-1-to-2"
    }
  }
}
```

If you need to mark a link as deprecated, use `deprecation` metadata on the link according to the Spring HATEOAS model and document what the target URI contains. Do not use the `version` field to indicate deprecated status.

## 18. Common Pitfalls

| Pitfall | Consequence | How to fix |
|---|---|---|
| Treating `alps.version` as an automatic API version | Clients expect the server to choose routes or representations from this field. | Treat it as metadata; define version-serving mechanisms separately. |
| Changing semantics while keeping the same version and URI | Older clients may misinterpret descriptors. | Create a new version when changes are incompatible. |
| Changing profile version just because host or route changed | Profile version becomes coupled to infrastructure deployment. | Only increment the version when profile semantics change per policy. |
| Assuming the `profile` relation and `Link.profile` are the same | Clients fail to find the profile document or misread metadata. | Distinguish the link relation from the link object's `profile` property. |
| Assuming the HAL media type version is the profile version | Confuses JSON format with business semantics. | Manage HAL, API versions, and profile versions independently. |
| Versioned URI does not match the document version | Difficult to tell which profile is actually served. | Test the URI and `alps.version` together. |
| Editing content at an already released versioned URI | Clients pinning the old URI receive unexpected new semantics. | Keep versioned URIs immutable; publish new URIs when needed. |
| Deleting the old profile as soon as a new one is released | Older clients fail abruptly. | Maintain a migration window and announce deprecation. |
| Testing only the version field | Descriptors or transitions can be wrong while tests still pass. | Assert the descriptors that clients actually use. |

## 19. Workflow for Managing Versions in Profiles

1. Define the resource semantics, relations, and transitions described by the profile.
2. Create the ALPS document and set `version` per your organization's convention.
3. Choose a stable profile URI or versioned URIs; document the content-change policy.
4. Advertise the URI via the `profile` relation and, where appropriate, `profile` metadata on resource links.
5. Distinguish profile versions from API/resource versions and media type versions.
6. Classify descriptor changes by compatibility level before releasing.
7. Keep the old profile available during migration if clients still use it.
8. Use `ETag`/`Last-Modified` and cache policies tailored to stable vs. versioned URIs.
9. Test profile links, media types, `alps.version`, and key descriptors over HTTP.
10. Document deprecation, replacement URIs, and end-of-support dates.

Versioning in profiles helps clients identify the version of semantics a resource is advertising. When ALPS versions, profile URIs, and compatibility policies are managed consistently, an API can evolve while clients continue discovering contracts, choosing appropriate handling, and migrating along a predictable path.

## References

- [Spring HATEOAS – ALPS media type](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.alps)
- [Spring HATEOAS – Alps API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/alps/Alps.html)
- [Spring HATEOAS – Link API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [RFC 6906 – The 'profile' Link Relation Type](https://www.rfc-editor.org/rfc/rfc6906)
- [ALPS – Application-Level Profile Semantics](https://alps.io/)
