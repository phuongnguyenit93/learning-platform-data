# Trailing Slashes, Case Sensitivity, and Routing Rules

In the **URI Design** chapter of the **INTEGRATION_API_REST** module, a readable path is only the starting point. An API also needs to define precisely how `/products` differs from `/products/`, whether uppercase is accepted, and which requests match which routes. Those decisions directly affect the API contract, caching, links, authorization, and testability.

This lesson uses a product catalog API to build a URI policy that can be implemented in Java/Spring or an equivalent technology. After this lesson, you will be able to:

- Distinguish URI comparison rules from application routing rules.
- Choose consistent handling for trailing `/` characters and case sensitivity.
- Design static routes, parameterized routes, and ID format constraints.
- Spot bugs caused by redirects or path normalization across multiple layers.
- Write test criteria verifying that public URIs obey the contract.

## 1. Public URIs and Application Routes

Consider the URI:

```text
https://api.example.com/api/v1/products/p_AbC42?sort=name#details
└─ scheme ─┘└── host ───┘└──────── path ─────────────┘└ query ┘└fragment┘
```

Components play distinct roles:

| Component | Example | Role during request processing |
|---|---|---|
| Scheme | `https` | Access protocol; handled at the connection or proxy layer |
| Host | `api.example.com` | Server or virtual host receiving the request |
| Path | `/api/v1/products/p_AbC42` | Path used to match an endpoint and extract path parameters |
| Query | `sort=name` | Operation parameters, typically for filtering, sorting, or pagination |
| Fragment | `details` | Client-side information; fragments are not sent in HTTP requests to the server |

In standard HTTP/1.1, the request arriving at the origin can be represented as:

```http
GET /api/v1/products/p_AbC42?sort=name HTTP/1.1
Host: api.example.com
```

A router does not necessarily inspect only the path. An endpoint may be selected by a combination of:

```text
host + HTTP method + path pattern + query/header/media type conditions
```

For instance, `GET /products` and `POST /products` share the same path yet perform two different operations. In Spring, conditions such as `params`, `headers`, `consumes`, and `produces` can also participate in selecting a handler if declared.

Two different URIs can still be mapped by the server to the same resource. However, the fact that two URIs currently return the same JSON does not prove that every client, cache, or proxy treats them as the same address.

## 2. Trailing Slashes Do Not Automatically Turn Endpoints into Directories

Compare:

```text
/api/v1/products
/api/v1/products/
```

These are two different paths as strings. No universal rule forces a REST API to treat them as equivalent. A server may:

1. Accept only one form.
2. Map both forms to the same handler.
3. Redirect one form to the canonical form.
4. Assign the two forms to two different resources, though that choice usually confuses business APIs.

In many web servers serving static files, a trailing `/` is associated with a directory. That behavior does not automatically apply to an API with its own router. `/products/` does not inherently mean a collection, and `/products` does not inherently mean a single product.

Distinguish `/` separating segments from a trailing `/` at the end of a path:

```text
/api/v1/products/p_AbC42
                ↑ separates collection and ID

/api/v1/products/p_AbC42/
                       ↑ trailing /
```

Omitting a trailing `/` does not permit omitting the other separators. `/api/v1/productsp_AbC42` is an entirely different path.

### 2.1. Why Choose One Canonical URI?

Suppose the same list is accessed via both `/products` and `/products/`:

- Clients may store two links for the same resource.
- Caches may create two entries if cache keys include both distinct paths.
- Logs and usage metrics may split into two buckets.
- OpenAPI documentation may describe only one form while runtime silently accepts both.
- Access policies may check one form while missing the other.

A **canonical URI** is the address the API commits to using in documentation and server-generated links. Choosing a canonical URI narrows the variants you need to support; by itself, it does not automatically fix cache or security configuration.

### 2.2. Trailing `/` Also Affects Relative Links

Consider the relative link `p_AbC42`:

| Base URI | Result of resolving relative link `p_AbC42` |
|---|---|
| `https://api.example.com/api/v1/products` | `https://api.example.com/api/v1/p_AbC42` |
| `https://api.example.com/api/v1/products/` | `https://api.example.com/api/v1/products/p_AbC42` |

When the base URI does not end with `/`, the final segment is replaced during relative link resolution. This is a URI resolution rule, not a Spring routing decision.

If the API emits links in responses, use absolute URIs or root-relative paths such as `/api/v1/products/p_AbC42` when appropriate for the deployment contract. If using relative links, clarify the base URI and test resolution. Do not assume string concatenation and URI resolution always produce the same result.

## 3. Case Sensitivity Must Be Evaluated Per Component

Avoid stating broadly that "URLs are case-insensitive." For HTTP URIs, distinguish:

| Component | Appropriate interpretation |
|---|---|
| Scheme | Case-insensitive; `HTTPS` and `https` have the same meaning |
| Domain-name host | Case-insensitive; `API.EXAMPLE.COM` and `api.example.com` indicate the same host |
| Path | Must not be assumed equivalent across casing variants by default; the application may define rules |
| Query names and values | No general rule mandates ignoring case; the API contract decides handling |
| IDs or slugs in path | May carry case-sensitive business meaning; must obey the identification contract |

Example:

```text
https://API.EXAMPLE.COM/api/v1/products
https://api.example.com/api/v1/products
```

These two URIs differ in host casing, not path. By contrast:

```text
https://api.example.com/api/v1/products
https://api.example.com/api/v1/Products
```

differ in path. The API may declare only the first form and return `404` for the second.

### 3.1. Fixed Segments Differ from Resource Identifiers

Use lowercase for fixed segments:

```text
/api/v1/products
/api/v1/customer-orders
```

This naming style reduces mistakes for readers and client authors. However, it does not mean you may convert the entire request path to lowercase.

Suppose the system has two valid IDs:

```text
p_AbC42
p_abc42
```

If the identifier contract is case-sensitive, they can point to two different products. A filter that lowercases the path can route requests to the wrong resource, break request signatures, or cause inconsistencies with permission checks.

Similarly, user-supplied slugs should only be normalized at creation according to a published rule. Once a slug becomes an identifier, changing the rule must be treated as a contract change.

A practical rule is: **API-defined fixed segments use lowercase; identifier values preserve casing per the ID type's rules**. Never run a blanket `toLowerCase()` over the entire URI, including the query.

### 3.2. Queries Must Not Be Automatically "Fixed" Along with the Path

The following requests do not automatically share the same meaning:

```http
GET /api/v1/products?status=ACTIVE
GET /api/v1/products?status=active
GET /api/v1/products?Status=ACTIVE
```

An API can define `status` as the sole parameter name and `ACTIVE` as the valid enum value. Other spellings must follow parameter rules: reject the value, ignore unknown parameters, or return an error, per the contract.

Do not lowercase query names or values just because fixed path segments are lowercase.

## 4. Three Strategies for Handling Non-Canonical URIs

Before configuring a router, choose how to handle variants. Never let accidental library behavior become your public policy.

| Strategy | Example with `/products/` | Pros | What needs management |
|---|---|---|---|
| Strict match | Return `404` when only `/products` is declared | Narrow contract, clear which URIs are supported | Clients must call the exact address |
| Explicit alias | Both paths return the same representation | Supports legacy clients without an extra round trip | Multiple URIs exist; must manage caches, links, and permissions |
| Redirect | Return a redirect to `/products` | Guides clients to the canonical URI | Extra request round trip; must pick status code and verify client replay |

Aliases should be declared intentionally. For example, a Spring handler can declare two explicit paths via `@GetMapping({"/api/v1/products", "/api/v1/products/"})` when no class-level prefix is added. Such a declaration expresses intent for that endpoint alone; do not enable system-wide normalization just to patch a single route.

### 4.1. Redirects and HTTP Methods

Not all redirect codes have the same effect:

| Code | Primary purpose | What to remember for methods |
|---|---|---|
| `301 Moved Permanently` | Permanent address change | Clients are permitted to change `POST` to `GET` when following |
| `302 Found` | Temporary redirect | Also risks clients changing `POST` to `GET` |
| `303 See Other` | Directs client to a resource to retrieve after an action | Usually used to fetch via `GET`, not to preserve a write operation |
| `307 Temporary Redirect` | Temporary redirect preserving method | Auto-following clients must preserve the method |
| `308 Permanent Redirect` | Permanent redirect preserving method | Auto-following clients must preserve the method |

Method preservation in `307`/`308` lets clients resend the operation with the same request body when they choose to follow the redirect. It does not guarantee every client will auto-follow or always forward credentials, especially across origins.

Example redirect for a read request:

```http
GET /api/v1/products/?page=2 HTTP/1.1
Host: api.example.com
```

```http
HTTP/1.1 308 Permanent Redirect
Location: /api/v1/products?page=2
Content-Length: 0
```

The query must keep its meaning and encoding. Never construct `Location` by decoding the entire query and concatenating strings arbitrarily. For endpoints permanently relocated, account for clients or caches remembering the redirect.

For write operations, do not treat redirects as an automatic way to make requests idempotent. `POST /orders/` redirected to `/orders` can still create duplicate orders if the client retries. Idempotency must be designed at the business layer using an appropriate mechanism, such as idempotency keys for operations requiring deduplication.

## 5. URI Policy Chosen for the Example API

This lesson adopts the following contract so examples share a single interpretation:

| Item | Policy |
|---|---|
| Canonical URI | No trailing `/`, except the root path `/` |
| Fixed segments | Lowercase, with `-` to separate words when needed |
| Product ID | Prefix `p_`, followed by one or more ASCII letters or digits; case-sensitive |
| Different casing in fixed segments | Not automatically converted; returns `404` if no matching route exists |
| Different casing in IDs | Looks up the exact ID sent; never switches to another ID |
| Trailing `/` variants | During compatibility period, only `GET`/`HEAD` on known routes redirect `308` to canonical URI |
| Write methods on trailing `/` variants | Not redirected; returns `404` because that path is not declared |
| Server-generated URIs | Always use the canonical form in `Location`, links, and documentation |

Redirection here is an explicitly configured compatibility policy, not a built-in property of REST or of the controller code below. If legacy client compatibility is unnecessary, you can return `404` for all trailing `/` variants; update the contract and test expectations accordingly.

Only redirect when the normalized form matches a route for an allowed method. Do not redirect every path ending with `/`; `/api/v1/unknown/` must still reach route-not-found handling.

Examples:

```text
GET  /api/v1/products/             → 308 to /api/v1/products
HEAD /api/v1/products/p_AbC42/      → 308 to /api/v1/products/p_AbC42
GET  /api/v1/Products              → 404
GET  /api/v1/products/p_AbC42       → finds exact product p_AbC42
GET  /api/v1/products/p_abc42       → finds exact product p_abc42
POST /api/v1/products/             → 404
```

A detail route can be structurally valid even if the corresponding resource does not exist. Thus, a request with a trailing `/` can be redirected to the valid path and then receive `404` on the follow-up request. You do not need to query the database just to determine the canonical path form.

## 6. Routing Rules: Separate Path Syntax from Business Data

A product-reading route table can be designed as follows:

| Method | Path | Interpretation |
|---|---|---|
| `GET` | `/api/v1/products` | Retrieve the products collection |
| `GET` | `/api/v1/products/featured` | Retrieve the featured products sub-collection or view |
| `GET` | `/api/v1/products/{productId}` | Retrieve a single product by ID matching `p_...` |

`featured` is a fixed segment defined by the API. `{productId}` is a parameter extracted from the request. Curly braces are route-notation syntax, not characters the client sends in the path.

### 6.1. Avoid Collisions Between Static and Dynamic Routes

If you declare an unconstrained parameter:

```text
/api/v1/products/featured
/api/v1/products/{productId}
```

then the string `featured` could also match as an ID. Some routers prioritize static routes, while others depend on declaration order or configuration. Never rely on accidental ordering without understanding the router you use.

With the lesson's ID policy:

```text
productId = p_ + one or more [A-Za-z0-9] characters
```

`featured` does not satisfy the ID constraint, so the two routes stay clearly separated. This also prevents newly added static names from shadowing an existing ID.

If the domain truly permits free-form IDs, design a separate namespace or reserve static keywords. Regex constraints must come from the ID contract; never arbitrarily restrict an existing ID format solely to make router configuration easier.

### 6.2. Matching a Path Does Not Mean Finding a Resource

Steps must be kept distinct:

```text
GET /api/v1/products/p_AbC42
        ↓
Match detail route and validate ID format
        ↓
Authenticate and authorize per API policy
        ↓
Look up exact ID p_AbC42
        ↓
Return representation or appropriate business error
```

This diagram illustrates responsibilities, not a mandatory execution order for every framework. A security filter may run before the router. Regardless of implementation order, the authorization layer and data-access layer must agree on which resource the path represents.

A valid ID format does not prove the ID exists. A matching regex does not prove the caller has permission to read that product.

### 6.3. Distinguish `404`, `405`, and Data Errors

For requests meeting required authentication conditions:

| Scenario | Designed outcome |
|---|---|
| No route exists for the path | `404 Not Found` |
| Target resource exists, but method is unsupported | `405 Method Not Allowed`, with `Allow` |
| Route and ID format are valid, but product does not exist | Normally `404 Not Found` |
| Handler receives request, but query parameter is invalid | Normally `400 Bad Request`, per error contract |

For a route supporting only reading a product, a response could be:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, OPTIONS
```

The actual list must reflect supported methods; `OPTIONS` may be handled by the framework. Never copy-paste this fixed list to every endpoint.

If the route regex rejects malformed IDs, requests may receive `404` immediately because no route matched. If you want `400` with an ID format explanation, let the route accept a broader segment and validate in the handler or validation layer. Those two choices produce different behaviors and must be documented in the contract.

Authentication layers or existence-hiding policies can change observed responses. When testing routing in isolation, send valid credentials so `401`/`403` is not mistaken for a routing error.

## 7. Java/Spring Example Implementing Read Routes

The following code illustrates canonical path declarations and ID constraints. `ProductCatalog` is a domain component that must be provided as a bean; the example does not implement persistence, pagination, or redirect filters.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/v1/products")
class ProductController {
    private final ProductCatalog catalog;

    ProductController(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping
    public List<ProductView> list() {
        return catalog.findAll();
    }

    @GetMapping("/featured")
    public List<ProductView> featured() {
        return catalog.findFeatured();
    }

    @GetMapping("/{productId:p_[A-Za-z0-9]+}")
    public ProductView get(
            @PathVariable("productId") String productId) {
        // Preserve the received ID intact, including letter casing.
        return catalog.findById(productId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND, "Product not found"));
    }
}

record ProductView(String id, String name, BigDecimal price) {}

interface ProductCatalog {
    List<ProductView> findAll();
    List<ProductView> findFeatured();
    Optional<ProductView> findById(String productId);
}
```

Key takeaways from the example:

- Class-level `@RequestMapping` sets the shared prefix; `@GetMapping` annotations append the rest.
- The static `/featured` route does not match the `p_...` ID pattern.
- `@PathVariable("productId")` binds the parameter explicitly by name.
- No lowercasing is performed on the ID before lookup.
- Invalid ID formats do not match this detail route.

Case-sensitivity policy must also be preserved in the business and database layers. For example, an ID column compared with a case-insensitive collation can treat two distinct IDs as identical even though the controller preserved the string.

Automatic trailing `/` matching and case-sensitivity behavior vary by framework, version, path matcher, and configuration. The annotations above only declare intended routes; verify the actual behavior of your deployed configuration. Never rely on one version's default to promise a contract across all versions.

If applying this lesson's redirect policy, configure the proxy or a dedicated component to detect read aliases and return `308`. Pick one primary component responsible for this so two layers do not bounce redirects back and forth between trailing and non-trailing `/` forms.

## 8. Path Normalization Must Be Consistent Across Layers

Public requests typically pass through multiple components:

```mermaid
flowchart LR
    C[Client] --> E[Gateway or reverse proxy]
    E --> S[Security filter]
    S --> R[Router]
    R --> H[Handler and business logic]
    E --> K[Cache if present]
```

If each layer sees a different path, policies that look right individually can fail together. For example, a proxy keeps double slashes `//`, a security filter inspects the raw string, and the router collapses them into a single slash before dispatching the handler.

Cases requiring explicit decisions:

| Request shape | Risk when layers interpret differently | Handling for the example contract |
|---|---|---|
| `/api//v1/products` | Double `/` may be kept or collapsed | Do not treat as a public alias; reject per configured rule |
| `/api/v1/products/p_A%2FB` | `%2F` may be treated as a path separator | IDs disallow `/`; reject instead of inferring a child route |
| `/api/v1/products/p_A%252FB` | Multiple decodes can turn it into `%2F`, then `/` | Prevent layers from repeatedly decoding |
| `/api/v1/./products` or `..` segments | Layers may resolve dot-segments differently | Block non-contract variants at the edge or align handling |
| Path with Unicode characters | Differing encoding or Unicode normalization forms | For this lesson's IDs, allow only the published ASCII set |

Exact error codes for paths rejected by the HTTP server or gateway must be specified per system. Do not assume every malformed request reaches the controller and returns `404`; upstream layers may return `400` or another configured error.

Encoded `?` or `/` characters must also never be bulk-replaced across the entire request-target before parsing structure. Delimiter characters must be processed strictly within their proper context.

One layer decoding a path and passing a structured representation to the next layer is different from multiple layers re-decoding the same string. Clarify whether the application receives the raw path, decoded path, or split segments; ensure routing, caching, and authorization agree on the exact target resource.

When constructing redirects, use only paths within an origin allowed by the API and preserve queries using a proper URI builder. Never use an arbitrary host from untrusted input to build redirect targets.

## 9. Contract Test Matrix

Assume test data contains product `p_AbC42` but not `p_abc42`. The gateway implements `GET`/`HEAD` redirects for single-trailing-`/` aliases; requests carry valid credentials. Read routes are declared as in the Java example.

| Request | Expectation | What is verified |
|---|---|---|
| `GET /api/v1/products` | `200` | Canonical collection URI |
| `GET /api/v1/products/` | `308`, `Location: /api/v1/products` | Read alias redirects to canonical form |
| `GET /api/v1/products/?page=2` | `308`, preserves `?page=2` in `Location` | Redirect preserves query semantics |
| `HEAD /api/v1/products/` | `308`, has `Location`, no response body | Alias policy also applies to `HEAD` |
| `GET /api/v1/Products` | `404` | Fixed segments are case-sensitive per configuration |
| `GET /api/v1/products/featured` | `200` | Static route is not captured as an ID |
| `GET /api/v1/products/p_AbC42` | `200`, exact `id` in body | Preserves ID casing during lookup |
| `GET /api/v1/products/p_abc42` | `404` with the stated dataset | Does not alter casing to match another product |
| `GET /api/v1/products/abc42` | `404` | Malformed ID does not match detail route |
| `POST /api/v1/products/p_AbC42` | `405`, with appropriate `Allow` | Path supports reading but not this method |
| `POST /api/v1/products/` | `404`, no redirect | Does not forward writes through aliases |
| `GET /api/v1/unknown/` | `404`, no redirect | Only redirects aliases of known routes |

The `page=2` parameter in the redirect case tests query preservation. Whether the redirected endpoint implements pagination is a separate contract and cannot be inferred from this test.

Test redirects in two modes:

1. Without following redirects: verify the `308` status and `Location` of the first response.
2. Following redirects in a controlled manner: confirm a single redirect hop, canonical final URI, and correct target resource.

Example inspecting the first response with curl:

```bash
curl --path-as-is -i 'https://api.example.com/api/v1/products/?page=2'
```

Without `-L`, curl does not follow redirects. Add appropriate credentials for your environment. For double-slash, dot-segment, or percent-encoding tests, verify both what was sent on the wire and what each layer logged; some clients normalize paths before requests leave the machine.

Direct controller tests are useful for verifying routes and IDs. End-to-end tests through the public address are still necessary to verify redirects, gateway rules, security filters, and caching. Those two levels validate different parts of the contract.

## 10. Recording the Contract in OpenAPI and Changing Live URIs

In OpenAPI, document only canonical paths for the operations the API exposes. For the example ID, the schema section can specify:

```yaml
paths:
  /api/v1/products/{productId}:
    get:
      summary: Retrieve a product by ID
      parameters:
        - name: productId
          in: path
          required: true
          description: Case-sensitive ID; preserve exact value when calling the API.
          schema:
            type: string
            pattern: '^p_[A-Za-z0-9]+$'
      responses:
        '200':
          description: Product found
        '404':
          description: Product not found or path not supported
```

This is a route excerpt, not a complete OpenAPI document. `pattern` communicates format to consumers and tooling; it does not automatically configure the router or enforce server-side validation. Runtime behavior must be implemented to match.

There is no need to duplicate every path just to list both trailing-`/` and non-trailing-`/` forms. If aliases are supported during a migration window, document the redirect policy, status codes, query preservation, and applicable methods separately. URIs in examples, SDKs, links, and `Location` headers must all follow the same canonical form.

When an API already has clients using multiple URI variants, changing normalization rules is a public behavior change. Transition in sequence:

1. Identify variants actually in use from properly collected logs.
2. Publish the canonical URI and per-method policy.
3. Update server-emitted links, documentation, and team-managed clients.
4. Put scoped aliases or redirects in place if compatibility is required.
5. Monitor errors, redirect counts, and traffic before retiring legacy variants.

If the URI participates in request signing, specify which form is signed and where normalization is permitted. Silently altering a path before or after signature verification can reject valid requests or create mismatches in target resource resolution.

## 11. Practice Exercise

A system currently accepts all four forms:

```text
/api/v1/Products/p_AbC42
/api/v1/products/p_AbC42
/api/v1/products/p_AbC42/
/api/v1/products/p_abc42
```

The development team wants to convert the entire request path to lowercase and strip every trailing `/` before routing.

Perform the following steps on the design:

1. Choose the canonical URI for resource `p_AbC42` and identify which parts may change casing.
2. Explain why lowercasing the entire path can alter the target resource.
3. Choose behavior for `GET`, `HEAD`, and `POST` on the trailing-`/` path; state whether to redirect.
4. Add route `/api/v1/products/featured` without colliding with the ID namespace.
5. Write test cases covering routing, `Location` headers, post-redirect methods, and returned data.
6. Identify which layer owns normalization and how to ensure authorization and data lookup use the same ID.

A solution consistent with this lesson's policy keeps `/api/v1/products/p_AbC42` as the canonical URI, preserves ID casing, and avoids blanket lowercasing across the path. Read variants with trailing `/` are redirected in a controlled manner; write variants are not auto-fixed. Different casing in fixed segments is accepted only if an explicit compatibility policy is declared. The static `featured` route stays isolated from IDs thanks to the `p_...` contract.
