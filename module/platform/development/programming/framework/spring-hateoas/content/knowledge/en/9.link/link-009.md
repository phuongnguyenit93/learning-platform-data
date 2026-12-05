# Link name

## Objectives

In Spring HATEOAS, a `Link` does not only contain a target URI and a relation. A link can also carry descriptive attributes such as `name`, `title`, `type`, `hreflang`, `deprecation`, and `profile`. The `name` attribute is an optional label attached to the link itself; it is useful when you need to distinguish or identify a link within a group of links sharing the same relation.

After this lesson, you will be able to:

- Distinguish a link relation (`rel`) from a link's `name` attribute.
- Create named links using the Spring HATEOAS API.
- Combine `name` with `title`, `type`, and other metadata.
- Use names to distinguish multiple links with the same relation in HAL representations.
- Test link names in JSON and keep the hypermedia contract stable.

## Relation and name have different roles

A link can be understood through two questions:

- `rel`: what relationship does this link have with the current resource?
- `name`: how is this specific link named or identified within that relation group?

For example, an invoice resource might publish links to download PDF and XML versions. Both share the `download` relation, because both are ways to download the invoice content. The `name` attribute distinguishes the specific variant:

~~~json
{
  "_links": {
    "download": [
      {
        "href": "/api/invoices/42/pdf",
        "name": "pdf",
        "title": "Download PDF invoice",
        "type": "application/pdf"
      },
      {
        "href": "/api/invoices/42/xml",
        "name": "xml",
        "title": "Download XML invoice",
        "type": "application/xml"
      }
    ]
  }
}
~~~

In the example:

- `download` is the relation, describing the general meaning of the links.
- `pdf` and `xml` are `name` values, helping identify each link within the `download` group.
- `title` is a descriptive label for users or display tools.
- `type` indicates the media type of the content the link leads to.

`name` does not replace `rel`. If relations were named `pdf` and `xml`, clients would have to know file types to understand the relationship. Using a common `download` relation along with a specific `name` separates action semantics from content format.

Not every link needs a `name`. For a single `self` link, the relation is usually sufficient for clients to find the current resource. Add `name` when it provides practical differentiation or meaning for clients.

## Creating a named link in Spring HATEOAS

Spring HATEOAS represents links using `org.springframework.hateoas.Link`. You can create a link from a controller mapping and attach `name` with `withName`:

~~~java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link pdfLink = linkTo(methodOn(InvoiceController.class)
        .downloadPdf(invoiceId))
        .withRel("download")
        .withName("pdf");
~~~

`linkTo(methodOn(...))` creates a URI based on the handler method's mapping. `withRel("download")` assigns the relation; `withName("pdf")` assigns a name to the link. The `with...` methods return a new `Link` with the corresponding metadata, so they can be chained to describe the link:

~~~java
Link pdfLink = linkTo(methodOn(InvoiceController.class)
        .downloadPdf(invoiceId))
        .withRel("download")
        .withName("pdf")
        .withTitle("Download PDF invoice")
        .withType("application/pdf");
~~~

To add the link to a representation:

~~~java
EntityModel<InvoiceResponse> model = EntityModel.of(response)
        .add(linkTo(methodOn(InvoiceController.class)
                .findById(invoiceId)).withSelfRel())
        .add(pdfLink);
~~~

If you need to add multiple variants, create a `Link` for each endpoint and attach the same relation with different names:

~~~java
Link pdf = linkTo(methodOn(InvoiceController.class)
        .downloadPdf(invoiceId))
        .withRel("download")
        .withName("pdf")
        .withType("application/pdf");

Link xml = linkTo(methodOn(InvoiceController.class)
        .downloadXml(invoiceId))
        .withRel("download")
        .withName("xml")
        .withType("application/xml");

model.add(pdf, xml);
~~~

When serialized to HAL, multiple links with the same relation can be represented as an array of link objects. Each object preserves the `href` and metadata of that link. Clients can filter links by the `download` relation, then use `name` or `type` to choose the appropriate variant.

## Using LinkRelation and IANA standard relations

Spring HATEOAS provides `LinkRelation` to represent a relation as its own type rather than passing arbitrary strings. For standard relations registered with IANA, prefer the constants in `IanaLinkRelations`:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of("/api/invoices/42", IanaLinkRelations.SELF);
Link item = Link.of("/api/invoices/42", IanaLinkRelations.ITEM);
Link collection = Link.of("/api/invoices", IanaLinkRelations.COLLECTION);
~~~

Common relations include:

| Relation | Meaning |
|---|---|
| self | The resource represented by the current response. |
| item | An element belonging to a collection. |
| collection | The collection associated with the resource or item. |
| next, prev | Navigation to the next or previous page. |
| first, last | Navigation to the first or last page. |
| edit | Link to the edit operation according to the API contract. |
| related | A related resource. |

For custom business relations such as `download`, `approve`, or `cancel`, standardize the names and document their semantics for clients. In public APIs requiring broad interoperability, you can use extension relation URIs per Web Linking conventions or CURIEs when supported by the hypermedia format. The relation name must describe the relationship; the `name` attribute only adds a way to identify a specific link.

Example using `LinkRelation` for a custom relation:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link cancel = Link.of(
        "/api/orders/42/cancellation",
        LinkRelation.of("cancel"))
        .withName("customer-request");
~~~

## Distinguishing name, title, and type

Spring HATEOAS supports several optional metadata attributes on links. Choosing the right attribute helps clients and display tools understand the link:

| Attribute | Role | Example |
|---|---|---|
| rel | Relationship of the link to the current resource. | download |
| name | Name identifying the link within that relation. | pdf |
| title | Title describing the link, typically used for display. | Download PDF invoice |
| type | Media type hint for the link target. | application/pdf |
| hreflang | Language of the target resource. | vi |
| deprecation | URI describing information about the link or relation being deprecated. | https://api.example.com/docs/deprecations/old-download |
| profile | URI describing the profile of the target resource. | https://api.example.com/profiles/invoice-pdf |

Example:

~~~java
Link vietnameseGuide = Link.of(
        "https://api.example.com/docs/invoices",
        LinkRelation.of("help"))
        .withName("invoice-guide")
        .withTitle("Invoice guide")
        .withType("text/html")
        .withHreflang("vi");
~~~

`name` should be short, stable, and suitable for machine consumption. `title` can be user-friendly text and can be localized. `type` is a format hint, not a guarantee that the server will always return that exact content; clients still need to handle the actual response and HTTP status.

Metadata attributes are optional. Do not populate `name`, `title`, or `type` just to make responses longer. Only publish information that is meaningful to clients, tools, or UIs consuming the API.

## Name in HAL and the API contract

HAL JSON represents links under `_links`. When a relation has only one link, the value is typically a single link object. When multiple links share a relation, the value can be an array of link objects. `name` is a property inside each link object, not a new relation and not a resource data field.

Example:

~~~json
{
  "_links": {
    "self": {
      "href": "/api/invoices/42"
    },
    "download": [
      {
        "href": "/api/invoices/42/pdf",
        "name": "pdf",
        "type": "application/pdf"
      },
      {
        "href": "/api/invoices/42/xml",
        "name": "xml",
        "type": "application/xml"
      }
    ]
  }
}
~~~

Clients can look up the `download` relation, then select the link whose `name` is `pdf` or `xml`. If clients rely on `name`, that name becomes part of the API contract and must remain stable. Changing `pdf` to `portable-document` can prevent existing clients from finding the expected variant even though the relation and URI still exist.

When a different media type is negotiated, how link metadata is represented may differ. Do not assume all hypermedia serializers preserve every attribute the same way HAL does. Test against the actual media types used by clients.

## Testing named links

MockMvc can verify the relation, `name`, and `type` in HAL responses. Example:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/invoices/{id}", invoiceId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.download[0].name").value("pdf"))
        .andExpect(jsonPath("$._links.download[0].type")
                .value("application/pdf"))
        .andExpect(jsonPath("$._links.download[1].name").value("xml"))
        .andExpect(jsonPath("$._links.download[1].type")
                .value("application/xml"));
~~~

The test snippet above illustrates a case where the assembler follows a stable ordering convention. Element order in a link array should not be the client's sole selection mechanism. If the API does not guarantee order, tests should also not force PDF to always be at index 0 and XML at index 1; look up elements by the `name` property using an appropriate JSONPath filter or parse the JSON and assert the set of values.

Beyond serialization, test that each named link points to the right endpoint and that the endpoint returns the appropriate media type. `name` and `type` are metadata describing the link; they do not replace testing the behavior of the target endpoint.

## Common mistakes

- **Confusing `name` with `rel`:** `rel` describes the semantic relationship; `name` identifies a specific link. Do not turn the relation into format names just to distinguish variants.
- **Using `name` instead of `title`:** `name` is suited for stable identifiers; `title` is descriptive text for display.
- **Using unstable names:** clients may depend on `name`. Choose names intentionally and manage changes as part of the contract.
- **Assigning the same name to unrelated links:** clients will struggle to distinguish them. `name` should be unique within a group of links sharing the same relation when differentiation is needed.
- **Assuming every serializer outputs `name`:** attributes may be represented differently depending on the media type. Test with the exact format negotiated by the API.
- **Relying on link order in arrays:** ordering should not be the identification key. Use `name`, `type`, or appropriate metadata.
- **Treating `type` as an absolute guarantee:** `type` is only advisory metadata; the endpoint still must return the correct content and headers.

## Workflow for naming links

1. Determine the semantic relationship of the link and choose a standard IANA relation or an appropriate custom relation.
2. Determine whether multiple links share the same relation or whether clients need to identify a specific variant.
3. If needed, assign a short, stable `name` that is unique within that relation group.
4. Use `title` for friendly descriptions, `type` for media type, and `hreflang` for language when helpful.
5. Build the `Link` using Spring HATEOAS APIs and attach it to `RepresentationModel` or `EntityModel`.
6. Test HAL JSON to verify `rel`, `name`, and metadata; test the target endpoint separately.

Properly naming links helps clients identify link variants while keeping relationship semantics consistent. In Spring HATEOAS, use `rel` to express the relationship to a resource and use `name` as additional metadata for each link when the API contract genuinely needs it.
