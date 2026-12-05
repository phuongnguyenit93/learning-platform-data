# The hreflang Attribute of Link in Spring HATEOAS

An API can provide the same resource in multiple languages. For example, an article has Vietnamese and English versions; the client needs to know which link leads to the language version the user wants to read. Spring HATEOAS allows attaching `hreflang` metadata to a `Link` to describe the language of the resource at the target URI.

`hreflang` is an attribute describing the language of the linked resource. It helps clients recognize which language an alternate link points to. This attribute does not translate content automatically, does not replace the server's language selection mechanism, and does not guarantee that the target resource is actually returned in the declared language. The server must construct URIs and representations consistent with the metadata it advertises.

## 1. What does hreflang describe?

In a hypermedia link, attributes describe different aspects of the link target:

| Attribute | Meaning |
| --- | --- |
| `href` | URI of the target resource. |
| `rel` | Relationship between the current resource and the target resource. |
| `hreflang` | Language of the target resource. |
| `type` | Media type hint for the target resource, e.g., `application/hal+json`. |
| `title` | Descriptive label for the link intended for users or clients. |
| `profile` | URI describing additional semantics or structure of the target resource. |

For example, a current article has an `alternate` link to the English version:

```json
{
  "_links": {
    "self": {
      "href": "/articles/42?lang=vi"
    },
    "alternate": {
      "href": "/articles/42?lang=en",
      "hreflang": "en",
      "title": "English version"
    }
  }
}
```

Here, `rel="alternate"` indicates this is an alternative representation of the resource; `hreflang="en"` indicates the target version uses English. Both attributes complement each other: the relation expresses the relationship, while `hreflang` describes the target's language.

## 2. hreflang values and BCP 47 language tags

`hreflang` values typically use BCP 47 language tags. Some common examples:

| Language tag | Language or variant |
| --- | --- |
| `vi` | Vietnamese. |
| `en` | English. |
| `en-GB` | English per United Kingdom regional conventions. |
| `en-US` | English per United States regional conventions. |
| `fr-CA` | French per Canadian regional conventions. |
| `zh-Hant` | Chinese using Traditional script. |

A language tag can include a language subtag, region, script, or other subtags according to BCP 47 rules. Common casing conventions use lowercase for the language subtag, uppercase for the region subtag, and title case for the script subtag, such as `en-GB` or `zh-Hant`. Language tag matching should not depend on case differences.

In Java, a `Locale` can be converted to a language tag using `toLanguageTag()`:

```java
Locale locale = Locale.forLanguageTag("fr-CA");
String languageTag = locale.toLanguageTag();
```

Do not use display language names such as `English`, `Tiếng Việt`, or `Français` as `hreflang` values. Use an appropriate language tag, such as `en`, `vi`, or `fr`.

The application should validate language tags from configuration or input according to the conventions supported by the system. Do not assume every user-supplied string is a valid language tag just because the `Link` API accepts that string.

## 3. Attaching hreflang with Link.withHreflang

Spring HATEOAS represents a link with the `Link` class. You can create a link with `Link.of(...)`, then call `withHreflang(...)` to add the language of the target resource:

```java
Link english = Link.of("/articles/42?lang=en", "alternate")
        .withHreflang("en");
```

To add links to a representation model:

```java
ArticleModel model = new ArticleModel(article.getId(), article.getTitle());

model.add(linkTo(methodOn(ArticleController.class)
        .show(article.getId(), "vi"))
        .withSelfRel());

model.add(Link.of("/articles/" + article.getId() + "?lang=en", "alternate")
        .withHreflang("en"));
```

The example illustrates a current article model in Vietnamese and an alternate link in English. In real applications, URIs should be built from controller mappings or an appropriate link builder to avoid manually concatenating path strings. Importantly, the target URI must actually select the English version.

`withHreflang` creates a `Link` carrying language metadata. You can check this value via `getHreflang()`, which is typically returned as an `Optional<String>`:

```java
assertThat(english.getHreflang()).contains("en");
```

If a link has no `hreflang`, `getHreflang()` has no value. Clients and servers should handle missing metadata without inferring the language from the relation name alone.

## 4. Multiple alternate links for multiple languages

A resource can have multiple language versions. In that case, the representation can publish multiple links with the `alternate` relation, each with its own `href` and `hreflang`.

```java
model.add(Link.of("/articles/42?lang=vi", "alternate")
        .withHreflang("vi")
        .withTitle("Tiếng Việt"));

model.add(Link.of("/articles/42?lang=en", "alternate")
        .withHreflang("en")
        .withTitle("English"));

model.add(Link.of("/articles/42?lang=fr", "alternate")
        .withHreflang("fr")
        .withTitle("Français"));
```

In HAL, multiple links with the same relation are typically represented as an array:

```json
{
  "_links": {
    "alternate": [
      {
        "href": "/articles/42?lang=vi",
        "hreflang": "vi",
        "title": "Tiếng Việt"
      },
      {
        "href": "/articles/42?lang=en",
        "hreflang": "en",
        "title": "English"
      },
      {
        "href": "/articles/42?lang=fr",
        "hreflang": "fr",
        "title": "Français"
      }
    ]
  }
}
```

Clients can iterate over the `alternate` links, compare `hreflang` against the user's preferred language, and select the matching URI. `title` can provide a display label; clients should not rely on `title` to determine the language tag because `hreflang` is the language metadata.

Do not publish an alternate link if the corresponding version does not exist or the user is not authorized to access it. If the resource only has Vietnamese and English versions, do not generate a `fr` link just to make the language list look complete.

## 5. Combining hreflang with controller-generated URIs

In Spring MVC, `WebMvcLinkBuilder` helps build URIs based on controller mappings. Example controller accepting an article ID and a language parameter:

```java
@RestController
@RequestMapping("/articles")
class ArticleController {

    @GetMapping("/{id}")
    ArticleModel show(
            @PathVariable UUID id,
            @RequestParam(defaultValue = "vi") String lang) {
        // Load content by id and lang, then create the model.
    }
}
```

You can create a link for a specific language by passing the corresponding argument to `methodOn`:

```java
Link english = linkTo(methodOn(ArticleController.class)
        .show(articleId, "en"))
        .withRel("alternate")
        .withHreflang("en");
```

`methodOn` allows Spring HATEOAS to inspect the mapping and request parameters to construct the URI. It does not execute the controller method or load content. When the query parameter name or mapping changes, the generated link updates to the new mapping.

Make sure the language selection logic in the controller matches the link. If `show(id, lang)` ignores the `lang` parameter and relies solely on `Accept-Language`, then a URI with `?lang=en` will be meaningless if the server never reads that query parameter. Conversely, if the endpoint selects language via a header, design the link and content negotiation contract accordingly instead of publishing a misleading URI.

## 6. Distinguishing hreflang from Accept-Language and Content-Language

These three concepts relate to language but serve different roles:

| Component | Where it appears | Role |
| --- | --- | --- |
| `hreflang` | Hypermedia link metadata. | Describes the language of the resource at the target URI. |
| `Accept-Language` | HTTP request header. | Client sends language preferences for the server to consider when selecting a representation. |
| `Content-Language` | HTTP response header. | Server describes the language of the representation in the current response. |

For example, a client wanting English content can send:

```http
GET /articles/42 HTTP/1.1
Accept: application/hal+json
Accept-Language: en-GB,en;q=0.9
```

The server can return the English representation and header:

```http
Content-Language: en-GB
```

In the HAL body, an `alternate` link might have `hreflang="vi"` pointing to the Vietnamese version. Thus, the `Content-Language` header describes the current response, while `hreflang` describes a link's target.

`hreflang` does not cause the server to automatically select a language. It also does not replace `Accept-Language`, does not replace `Content-Language`, and is not a content translation mechanism. If the server varies responses by `Accept-Language`, consider caching policies and the `Vary: Accept-Language` header where appropriate.

## 7. hreflang in HAL and client compatibility

HAL allows link metadata to be represented alongside `href`. A HAL-aware client can read the `hreflang` field on each link. Single link example:

```json
{
  "_links": {
    "alternate": {
      "href": "/articles/42?lang=en",
      "hreflang": "en"
    }
  }
}
```

If a relation has multiple links, the client needs to handle both the case where HAL returns an object and the case where it returns an array of objects. Do not assume `alternate` is always a single object when the API can publish multiple language versions.

Not every client uses `hreflang`. Simple clients may only read `href`; multilingual clients may use language tags to choose. Therefore, the server must publish independently working URIs and keep relation semantics stable. Metadata makes clients smarter but does not replace direct accessibility of the target resource.

If the API supports media types other than HAL, check how the serializer represents link metadata for each media type. Do not assume all hypermedia formats share HAL's JSON structure.

## 8. Testing hreflang in unit tests

You can test metadata directly on `Link` without making HTTP calls:

```java
@Test
void createsAlternateLinkWithLanguage() {
    Link link = Link.of("/articles/42?lang=en", "alternate")
            .withHreflang("en");

    assertThat(link.getRel().value()).isEqualTo("alternate");
    assertThat(link.getHref()).isEqualTo("/articles/42?lang=en");
    assertThat(link.getHreflang()).contains("en");
}
```

If the model has multiple `alternate` links, verify all language tags and their corresponding URIs:

```java
List<Link> alternates = model.getLinks().stream()
        .filter(link -> link.getRel().value().equals("alternate"))
        .toList();

assertThat(alternates)
        .extracting(link -> link.getHreflang().orElse(""))
        .containsExactlyInAnyOrder("vi", "en", "fr");
```

The example uses `Stream.toList()`, available since Java 16. On older Java versions, you can use `collect(Collectors.toList())`. Tests should also check each language's `href` to avoid cases where metadata is right but the URI points to the same version.

## 9. Testing HAL serialization with MockMvc

Unit tests confirm that `Link` has metadata in memory. HTTP tests confirm that metadata is emitted in HAL. Example:

```java
mockMvc.perform(get("/articles/{id}", articleId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.alternate.href").value(
            "/articles/" + articleId + "?lang=en"))
    .andExpect(jsonPath("$._links.alternate.hreflang").value("en"));
```

If there are multiple `alternate` links, JSONPath must access the right array element or use a matcher to find the element by `hreflang`. Do not depend on link ordering if ordering is not part of the API contract.

Beyond metadata, verify that the target URI actually returns content in the declared language. For example, call the English link and assert that the response has `Content-Language: en` or English content according to the application's contract. This is an important test to avoid advertising an `hreflang` that does not match the actual resource.

## 10. Common mistakes when using hreflang

**Using language names instead of language tags.** Values like `English` or `Tiếng Việt` are not proper declarations. Use `en` or `vi`.

**Attaching hreflang for the current response's language.** `hreflang` describes the language of the target resource in the link. The language of the current response can be described using `Content-Language`.

**Thinking hreflang automatically selects the language.** This attribute only provides metadata. The URI or content negotiation mechanism still determines how the server returns the right version.

**Declaring the wrong target language.** If the link states `en` while the endpoint returns Vietnamese, clients may pick the wrong version. Test link targets.

**Using the same URI for all versions without a selection rule.** If the URI does not distinguish languages and the server does not use headers to choose representations, alternate links do not help clients reach the right version.

**Assuming there is only one alternate link.** A resource can have multiple versions. Clients need to handle both single objects and link arrays according to HAL structure.

**Not validating language tags.** Misconfigured data or unsupported tags can mislead clients. Restrict published languages to versions that actually exist.

## 11. Guidelines for designing multilingual APIs

When publishing multiple language versions, standardize on one language selection convention across the API. Common options include:

- Using a query parameter such as `?lang=vi` or `?lang=en` when you want the URI to clearly show the version.
- Using a path segment such as `/vi/articles/42` or `/en/articles/42` when language is a stable part of the URI identifier.
- Using `Accept-Language` when the server selects the representation based on client preferences and the URI does not need to change.

Each approach has different implications for caching and URI sharing. If the same URI returns different representations by header, configure caching properly with the selection criteria. If the language is in the URI, versions have distinct URIs and are easier to link to directly.

Only publish the `alternate` relation with `hreflang` for versions the API actually supports. Keep relations stable, use standard language tags, and ensure target URIs follow the documented language policy.

## 12. Practice exercise and completion criteria

Extend the article API to support Vietnamese and English:

1. Create an article model with a `self` link to the current version.
2. Add two `alternate` links, one with `hreflang="vi"` and one with `hreflang="en"`.
3. Construct target URIs so each link actually returns the matching language version.
4. Add `title` to each link so the UI can display a language label.
5. Check `Link.getHreflang()` in unit tests.
6. Verify that HAL JSON contains the proper `href`, `rel`, and `hreflang`.
7. Call each target URI and confirm the content or `Content-Language` matches the advertised tag.
8. Try sending an `Accept-Language` differing from the language in the URI and determine the API's precedence rule.

You understand `hreflang` when you can explain the target resource's language, create a `Link` using `withHreflang`, publish multiple `alternate` links, distinguish link metadata from HTTP headers, and test both metadata and actual content at the target URI. This helps clients discover the right language version in a multilingual hypermedia API.
