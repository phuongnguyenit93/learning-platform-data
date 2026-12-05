# Code on Demand

**Code on demand** is an optional constraint in the REST architecture. The server can transfer executable code to the client to extend client capabilities at runtime. A browser downloading a JavaScript module from a server and executing that module is a familiar example. Instead of packaging all behavior into the client application upfront, the client can receive additional behavior when needed.

In the Spring HATEOAS module, code on demand should be understood alongside hypermedia: links can help clients discover a resource containing code, but links and executable code are two distinct things. Spring HATEOAS helps build representations and links; it does not download, verify, or execute code on the client itself.

## Role of code on demand in REST

REST is described by a set of architectural constraints. The commonly cited constraints are client-server, stateless, cacheable, uniform interface, layered system, and code on demand. The first five form the foundation of the REST style; **code on demand is optional**. An API can conform to REST without sending executable programs to clients.

Code on demand enables the server to extend client functionality by sending code that the client's environment can run, such as JavaScript in a browser. This approach can reduce the amount of logic pre-installed in the client and allow adding behavior without re-releasing the entire client application. In return, the client must trust the code source, support the corresponding execution environment, and accept the implications for security, performance, and compatibility.

Do not confuse code on demand with **HATEOAS**. HATEOAS requires clients to navigate application state through hypermedia controls in representations. Code on demand allows the server to send additional code for the client to execute. An API can provide HATEOAS links without sending code; conversely, a web page can load JavaScript without designing its API according to HATEOAS.

## How the flow works

A simple flow can unfold as follows:

1. The client sends a request to fetch a resource, such as an order.
2. The server returns the order representation, containing data and hypermedia links.
3. If the client recognizes a relation used to discover a client module, it reads the link's `href` and metadata.
4. The client checks whether the code origin is on its trusted list and whether the content type is supported.
5. The client downloads the module, inspects the response, and executes it according to the application's policy.
6. The module extends the client UI or behavior; when it needs to access data, it continues using the API and published links.

The decision point rests with the client: the client must understand the relation, support the media type, and have a policy permitting code execution. The server emitting a link does not force the client to download or run the target resource.

## Example with Spring HATEOAS and a JavaScript module

Suppose an API returns an order and also advertises a JavaScript module capable of rendering a widget for the order screen. The application establishes the relation URI `https://api.example.com/rels/client-module` to point to this module. This is an API-defined relation; the client must know its meaning via the API contract and the server must keep the relation's semantics stable.

A controller can serve the module as a separate resource:

```java
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/client-modules")
class ClientModuleController {

    @GetMapping(value = "/order-panel.js", produces = "text/javascript")
    ResponseEntity<Resource> orderPanel() {
        Resource module = new ClassPathResource("client-modules/order-panel.js");
        return ResponseEntity.ok()
            .contentType(MediaType.parseMediaType("text/javascript"))
            .body(module);
    }
}
```

The example assumes `client-modules/order-panel.js` resides under `src/main/resources`. In a real application, you can use Spring Boot's static resource handling or a static asset server to serve the module. What matters is that the server returns the correct code content and appropriate media type.

The order resource controller can attach a link to the module in its representation:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

EntityModel<Order> toModel(Order order) {
    Link self = linkTo(methodOn(OrderController.class).one(order.getId()))
        .withSelfRel();

    Link clientModule = linkTo(
            methodOn(ClientModuleController.class).orderPanel())
        .withRel("https://api.example.com/rels/client-module")
        .withType("text/javascript");

    return EntityModel.of(order, self, clientModule);
}
```

This is an illustrative method that can live in a controller or assembler; `Order`, `OrderController`, and data access belong to the application. `withRel(...)` attaches the agreed relation URI to the link, while `withType("text/javascript")` provides a hint about the target content type. `type` is only link metadata, not a directive forcing the browser to execute code.

With HAL JSON, an illustrative representation might look like this:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "https://api.example.com/rels/client-module": {
      "href": "https://api.example.com/client-modules/order-panel.js",
      "type": "text/javascript"
    }
  }
}
```

The client can recognize the relation URI `https://api.example.com/rels/client-module` and load the module. The following example demonstrates checking the origin before importing:

```javascript
const response = await fetch("https://api.example.com/orders/42", {
  headers: { Accept: "application/hal+json" }
});

if (!response.ok) {
  throw new Error(`Failed to load order: ${response.status}`);
}

const order = await response.json();
const moduleLink = order._links?.["https://api.example.com/rels/client-module"];

if (moduleLink?.type === "text/javascript") {
  const moduleUrl = new URL(moduleLink.href, response.url);
  const trustedOrigins = new Set(["https://api.example.com"]);

  if (!trustedOrigins.has(moduleUrl.origin)) {
    throw new Error("Untrusted module origin");
  }

  const orderPanel = await import(moduleUrl.href);
  orderPanel.installOrderPanel(order);
}
```

The downloaded module can export a UI installation function:

```javascript
export function installOrderPanel(order) {
  const panel = document.querySelector("#order-panel");
  if (!panel) return;

  const message = document.createElement("p");
  message.textContent = `Order ${order.id}: ${order.status}`;
  panel.replaceChildren(message);
}
```

The client snippet is only a conceptual example. An application needs the `#order-panel` element, network error handling, and module version control. When importing modules from another origin, browsers also enforce CORS rules for JavaScript modules and the page's Content Security Policy. The origin check in the example is a basic allowlist layer, not a replacement for code release and review processes.

## Benefits and limitations

Code on demand can offer several benefits:

- **Client extensibility:** the server provides additional behavior to capable clients without bundling every feature into the initial installation.
- **On-demand loading:** clients only download a module when the representation and current state indicate the module is useful.
- **Separation of data and behavior:** the API can keep returning resource data, while UI or supplementary processing code is distributed as a separate resource.

However, this mechanism also has limitations:

- The client must have a runtime compatible with the module's language and version.
- Downloaded code can increase load time, network cost, and debugging complexity.
- The client must trust the server publishing the code. A malicious module can execute with the page's privileges, read data accessible to the page, or send requests on behalf of the user.
- Both sides must manage compatibility between the module, representation data, and the endpoints the module calls.
- Not every REST client has the capability or policy permitting execution of downloaded code; data-only clients can ignore this relation.

## Security and operational principles

Only distribute code from sources trusted by the organization and vetted through review, testing, and release pipelines. For browsers, use HTTPS, restrict origins allowed to load scripts, configure an appropriate Content Security Policy, and avoid loading modules from arbitrary URLs supplied by input data. Never use `eval` or arbitrary string-execution mechanisms to run content from responses.

Module code runs in the client environment and may share the same privileges as application code on the page. Therefore, do not place secrets or privileged credentials inside modules; do not treat hiding a link as an authorization mechanism; and always authenticate and authorize every API request on the server. If untrusted code must be executed, consider an appropriate isolation environment rather than importing directly into the main application.

Version module URLs or maintain a clear cache strategy to avoid clients running stale code against a newer API contract. The server must advertise accurate content types; the client must handle cases where the link is absent, the module fails to load, or versions are incompatible. Hypermedia links help discover resources, but they do not eliminate the need for code lifecycle management.

## When should it be used?

Code on demand fits when clients have a reliable runtime, a clear need to extend behavior, and the benefits of on-demand module distribution outweigh security, operational, and compatibility costs. A common example is a web application loading UI modules per functional area.

For a typical Spring HATEOAS REST API, returning `EntityModel`, `CollectionModel`, HAL, and links to resources is usually sufficient for clients to navigate and act. Only add links to executable code when sending behavior to the client is genuinely needed. Keep three points in mind: code on demand is optional in REST; hypermedia links can help discover modules but do not execute them automatically; and the decision to download, trust, and run code must always sit within an intentional client policy.
