# Link type

In a REST API with hypermedia, a link does not only contain a URI for the client to access. A link can also carry metadata that helps the client understand the target. One useful piece of metadata is `type`: a hint about the media type of the representation the client may receive when following the link. With Spring HATEOAS, this value can be set using `withType(...)` when creating a `Link`.

For example, an order might provide a `download` link to an invoice file. The `download` relation indicates the purpose of the link; `type: application/pdf` hints that the link target returns a PDF document. The client can use this information to choose an icon, decide how to open it, or determine whether that format is supported.

## What does `type` describe?

In the Web Linking model, `type` is a media-type hint for the resource at the link target. The value is typically a media type such as:

| `type` value | Suggested representation |
| --- | --- |
| `application/hal+json` | JSON resource in HAL format. |
| `application/json` | JSON data. |
| `application/pdf` | PDF document. |
| `text/html` | HTML page. |
| `image/png` | PNG image. |

`type` is meaningful when the client wants a preliminary idea of the content kind at the target without fetching the resource first. For instance, a UI can show a PDF download button for a link with type `application/pdf`, or choose a viewer suited to the advertised media type.

This is advisory information, not an immutable guarantee that the server will definitely return that exact media type under all circumstances. The target may depend on content negotiation, access permissions, resource state, or server configuration. The client still needs to inspect the actual `Content-Type` in the HTTP response.

## Distinguishing `type`, `rel`, `Accept`, and `Content-Type`

These concepts appear close together but answer different questions:

| Component | Question answered | Example |
| --- | --- | --- |
| `rel` | What relationship or purpose does this link have with the current resource? | `self`, `next`, `download`, `invoice` |
| Link `type` | What media type of representation can the link target provide? | `application/pdf` |
| HTTP `Accept` | Which media types does the client want the server to return for this request? | `Accept: application/pdf` |
| HTTP `Content-Type` | What format does the current response body actually have? | `Content-Type: application/pdf` |

For example, a HAL response might advertise a link like this:

```json
{
  "id": "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042",
  "status": "PAID",
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042",
      "type": "application/hal+json"
    },
    "download": {
      "href": "https://shop.example/api/orders/7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042/invoice",
      "type": "application/pdf",
      "title": "Download PDF invoice"
    }
  }
}
```

Here `rel` is the relation name under `_links` (`self` and `download`). The `type` attribute describes the media type of the representation at the target URI. It does not describe the JSON format of the current HAL response as a whole. The HAL response itself is identified by the HTTP media type of the response, typically `application/hal+json`.

When the client follows the `download` link, it can send `Accept: application/pdf`. The server returns the file and sets `Content-Type: application/pdf` if the actual content is PDF. `type` in the link helps the client prepare the request, while `Accept` and `Content-Type` still perform HTTP format negotiation and confirmation.

## Setting type with Spring HATEOAS

Spring HATEOAS provides `withType(String)` on links and link builders. The argument is a media type string, commonly taken from Spring constants such as `MediaType.APPLICATION_PDF_VALUE` or `MediaTypes.HAL_JSON_VALUE`.

For example, an assembler creates a self link to the HAL representation and a link to download the PDF invoice:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler {

    public EntityModel<OrderDto> toModel(Order order) {
        OrderDto dto = new OrderDto(
                order.getId(), order.getStatus().name(), order.getTotalAmount());

        return EntityModel.of(dto,
                linkTo(methodOn(OrderController.class)
                        .one(order.getId()))
                        .withSelfRel()
                        .withType(MediaTypes.HAL_JSON_VALUE),
                linkTo(methodOn(OrderController.class)
                        .downloadInvoice(order.getId()))
                        .withRel("download")
                        .withType(MediaType.APPLICATION_PDF_VALUE)
                        .withTitle("Download PDF invoice"));
    }
}
```

`withType(...)` attaches metadata to the link. It does not configure `produces` on the controller and does not convert responses to PDF automatically. The target endpoint must itself return the proper content and media type.

Example controller publishing two representations with separate media types:

```java
import java.util.UUID;

import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    EntityModel<OrderDto> one(@PathVariable UUID id) {
        return assembler.toModel(service.findById(id));
    }

    @GetMapping(value = "/{id}/invoice", produces = MediaType.APPLICATION_PDF_VALUE)
    ResponseEntity<ByteArrayResource> downloadInvoice(@PathVariable UUID id) {
        byte[] pdf = service.createInvoicePdf(id);
        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_PDF)
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        "attachment; filename=invoice-" + id + ".pdf")
                .body(new ByteArrayResource(pdf));
    }
}
```

`OrderService.createInvoicePdf` represents the application logic to generate or retrieve the PDF file. The controller declares `produces = MediaType.APPLICATION_PDF_VALUE` and returns the corresponding `Content-Type`. The link assembler uses the same `downloadInvoice` method to build the URI from the mapping, and sets `type` to `application/pdf` to describe the target representation.

If creating a link from a known URI without deriving it from a controller, you can use `Link.of(...)`:

```java
import org.springframework.hateoas.Link;
import org.springframework.http.MediaType;

Link documentation = Link.of(
        "https://docs.example.com/orders",
        "documentation")
        .withType(MediaType.TEXT_HTML_VALUE)
        .withTitle("Order documentation");
```

For internal URIs, a controller link builder is generally safer because the URI is generated from the active mapping. For external URIs, `Link.of` is suitable when the address comes from configuration or a trusted data source.

## How does HAL serialize type?

In HAL, link metadata is serialized inside the relation's object. Example:

```json
{
  "_links": {
    "download": {
      "href": "https://shop.example/api/orders/42/invoice",
      "type": "application/pdf",
      "title": "Download PDF invoice"
    }
  }
}
```

`href` is the target URI; `type` is the media-type hint; `title` is a human-readable label for users or tools. Clients can read these attributes to present the link appropriately. `type` is optional metadata: if the server does not know the target media type or the endpoint supports multiple representations via content negotiation, this attribute can be omitted instead of advertising a misleading value.

A relation can have multiple links. If links under the same relation point to different content types, each link can carry its own `type`. However, keep the relation naming such that the overall meaning remains consistent and clients can select the appropriate link based on metadata.

## When should `type` be set?

Set `type` when the server knows with reasonable certainty what media type the target URI provides and that information helps clients make decisions before accessing it. For example:

- A `download` link pointing to a stable PDF file.
- An `image` link pointing to a PNG or JPEG image.
- A `self` link pointing to a HAL JSON resource with an established media type.
- A `documentation` link pointing to an HTML page.

You can omit `type` in the following cases:

- The target supports multiple media types and the server does not know which one the client will choose.
- The media type may vary by state or configuration without the response publishing it explicitly.
- The information is merely guessed from a URI file extension.
- The link points to an uncontrolled endpoint without reliable metadata.

Do not use `type` to replace `rel`. `rel` indicates which relationship the client is following; `type` indicates the suggested representation type at the target. An `invoice` link can have type `application/pdf`; the `invoice` relation must still remain consistent even if the system changes how files are stored or changes the target URI.

## Testing type metadata

Testing HAL responses helps protect link metadata as part of the API contract. With MockMvc, you can verify the relation, URI, and type:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderLinkTypeTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void invoiceLinkAdvertisesPdfMediaType() throws Exception {
        String id = "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042";

        mockMvc.perform(get("/api/orders/{id}", id)
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.download.type")
                        .value("application/pdf"))
                .andExpect(jsonPath("$._links.download.href")
                        .value(org.hamcrest.Matchers.endsWith("/api/orders/" + id + "/invoice")));
    }

    @Test
    void invoiceEndpointReturnsPdfContentType() throws Exception {
        mockMvc.perform(get("/api/orders/{id}/invoice",
                        "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042")
                        .accept("application/pdf"))
                .andExpect(status().isOk())
                .andExpect(content().contentType("application/pdf"));
    }
}
```

The tests require fixtures with the corresponding order and generatable invoice data. The first test verifies the `type` metadata that clients see in HAL; the second test verifies that the endpoint actually returns PDF. These two checks complement each other: one verifies the hint in the link, and the other verifies the actual HTTP media type.

Common mistakes:

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Confusing `type` with `rel` | Clients misunderstand the link's purpose. | Use `rel` for the relationship and `type` for the target media type. |
| Setting `type` while the endpoint returns another format | Clients pick the wrong content handler. | Keep metadata aligned with `produces` and test `Content-Type`. |
| Thinking `withType` configures the controller automatically | The endpoint does not actually return the hinted representation. | Configure `produces` and the response body separately on the endpoint. |
| Using URL file extensions as `type` | Media type may be wrong or outdated. | Use a server-controlled and verified media type. |
| Using `type` instead of content negotiation | Clients cannot negotiate the desired format. | Send `Accept` and read the response `Content-Type`. |

## Design principles

- Use `withType(String)` to add a media-type hint to a link when the target representation kind is known.
- Use standard media type values such as `application/pdf`, `text/html`, or `application/hal+json`.
- Keep `rel` to describe relationship semantics; do not use `type` as an action name.
- Align the type hint with `produces` and the `Content-Type` of the target endpoint.
- Treat `type` as a hint and always handle responses based on actual HTTP headers.
- Test both the `type` attribute in HAL and the actual media type of the endpoint.

The `type` attribute helps clients understand the content at a link target in advance and prepare appropriate handling. When published accurately, it adds useful information to hypermedia without altering the role of relations, content negotiation, or HTTP response headers.
