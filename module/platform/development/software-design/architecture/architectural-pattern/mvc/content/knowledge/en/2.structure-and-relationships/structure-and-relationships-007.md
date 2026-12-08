# One Model Serving Multiple Views

In the Model–View–Controller (MVC) architecture, a single Model can provide state and business behavior to multiple Views. The same product, order, or customer profile can be presented as a list, a detail page, an admin screen, a mobile interface, or a printable document. Each View serves a different purpose, yet they still reflect the same data source and the same business rules.

This relationship helps the application keep data consistent, avoid duplicating business logic per screen, and allow presentation changes with minimal impact on the core. To achieve this, it is necessary to clearly distinguish the business Model, data tailored for a View, and the Model object provided by a web framework to templates.

## 1. Why Does One Model Need to Serve Multiple Views?

An application often has multiple views of the same object. For example, a product management system may need:

- A list page displaying name, price, and stock availability for quick buyer comparison.
- A detail page displaying description, shipping info, and purchase options.
- An admin page additionally showing internal codes, publication status, and inventory audit details.
- A print or report page presenting data in a layout suitable for paper or archival documents.

If each screen maintained its own copy of data and implemented its own update rules, those copies could drift out of sync. For instance, the detail page might show the new price while the list page still uses the old price; or one View allows ordering while another View considers the product out of stock.

In MVC, Views should rely together on a consistent business model. When a product's price changes, pricing rules are handled in the business layer. Views read the new state and present it in their own ways. Thus, having multiple displays does not create multiple sources of truth for the same business logic.

## 2. Understanding the Concept of "One Model" Correctly

"One Model" does not mean the entire application has only a single Java class, one shared object for every request, or a singleton holding all data. In MVC, the Model is the part representing state, data, and business rules that the application must manage. Depending on scale, this part may comprise several components:

- Entities or domain objects representing business concepts such as Product, Order, and Customer.
- Domain services containing business rules that do not belong exclusively to a single entity.
- Application services coordinating a use case, such as finding products or creating an order.
- Repositories providing ways to query and persist state.

These components collaborate to form the application's Model part. Multiple Views can use the same Model through Controllers and application services.

What needs to be shared is the authoritative business definition and state. Data sent to each View can differ. A list page only needs name and price; a detail page also needs description; an admin page may need publication status. Therefore, sharing the same Model does not force every View to receive the exact same data structure.

### Distinguishing Three Commonly Confused Concepts

| Concept | Role | Example |
|---|---|---|
| Business Model | Holds state and rules of the business domain | Product, Order, ProductService |
| ViewModel or DTO | Packages data suited to a screen or response contract | ProductListItemView, ProductDetailView |
| Spring MVC Model | Container of attributes that the Controller passes to a template during a request | org.springframework.ui.Model |

In particular, Spring MVC's `org.springframework.ui.Model` is a data container serving the View rendering process. It is not the entire business Model of the MVC architecture. Naming variables `uiModel` or `viewModel` in Controllers helps avoid this confusion.

## 3. Relationship Between Model, Controller, and Multiple Views

The Controller receives the request, invokes the appropriate use case, prepares data for the requested presentation, and selects a View. Views read the prepared data and display it. The Controller should not contain core business rules itself; Views should not decide business logic themselves either.

~~~mermaid
flowchart LR
    U[User] --> C[Controller]
    C --> A[Application Service]
    A --> M[Business Model]
    M <--> R[(Repository and database)]
    A --> C
    C --> P1[Projection for list]
    C --> P2[Projection for detail]
    C --> P3[Projection for admin]
    P1 --> V1[List View]
    P2 --> V2[Detail View]
    P3 --> V3[Admin View]
~~~

The diagram illustrates three points:

1. Multiple Views can share the same business Model part.
2. The Controller or presentation layer transforms business data into structures tailored for each View.
3. Each View is only responsible for presenting the data it receives.

One Controller can choose multiple Views for different routes. Conversely, multiple Controllers can share a single application service or Model. The exact organization depends on use case boundaries and application scale; what matters is that Controllers do not duplicate business rules.

## 4. Example: Product Model Serving List View and Detail View

Suppose an e-commerce application has a product Model with ID, name, description, price, and availability. Both the list page and detail page need product information, but their presentation needs differ.

### 4.1. Shared Business Model

The simplified example below uses a Java record to focus on relationships between classes:

~~~java
import java.math.BigDecimal;

public record Product(
        long id,
        String name,
        String description,
        BigDecimal price,
        boolean available
) {
}
~~~

The application service supplies product data for use cases. Querying, checking whether a product is permitted for display, and related business rules are the responsibility of the application or domain layer.

~~~java
import java.util.List;

public interface ProductService {
    List<Product> findPublishedProducts();

    Product getPublishedProduct(long id);
}
~~~

In a real application, the service may call repositories, check access permissions, apply filters, and handle product-not-found cases. The Controller does not need to know how the database is queried.

### 4.2. Creating Separate Data Structures for Each View

The list View only needs a concise set of fields:

~~~java
import java.math.BigDecimal;

public record ProductListItemView(
        long id,
        String name,
        BigDecimal price
) {
    public static ProductListItemView from(Product product) {
        return new ProductListItemView(
                product.id(),
                product.name(),
                product.price()
        );
    }
}
~~~

The detail View also needs the description and purchasable status:

~~~java
import java.math.BigDecimal;

public record ProductDetailView(
        long id,
        String name,
        String description,
        BigDecimal price,
        boolean available
) {
    public static ProductDetailView from(Product product) {
        return new ProductDetailView(
                product.id(),
                product.name(),
                product.description(),
                product.price(),
                product.available()
        );
    }
}
~~~

These two data types are projections for presentation. They are built from the same `Product` but have different structures. As a result, the list View does not receive fields it does not use; the detail View can receive the extra information it requires.

### 4.3. Controller Selects View and Passes Data

With Spring MVC, a Controller can return two different templates:

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;

@Controller
@RequestMapping("/products")
public class ProductController {

    private final ProductService productService;

    public ProductController(ProductService productService) {
        this.productService = productService;
    }

    @GetMapping
    public String list(Model uiModel) {
        var products = productService.findPublishedProducts()
                .stream()
                .map(ProductListItemView::from)
                .toList();

        uiModel.addAttribute("products", products);
        return "products/list";
    }

    @GetMapping("/{id}")
    public String detail(
            @PathVariable long id,
            Model uiModel
    ) {
        Product product = productService.getPublishedProduct(id);
        uiModel.addAttribute(
                "product",
                ProductDetailView.from(product)
        );
        return "products/detail";
    }
}
~~~

When a user visits `/products`, the Controller retrieves the list of `Product`s, maps each item to `ProductListItemView`, and selects the `products/list` template. When visiting `/products/42`, the Controller fetches the same business Model type, maps it to `ProductDetailView`, and selects the `products/detail` template.

The processing flow can be summarized as follows:

~~~mermaid
sequenceDiagram
    actor User as User
    participant C as ProductController
    participant S as ProductService
    participant M as Product Model
    participant V as View
    User->>C: GET /products
    C->>S: findPublishedProducts()
    S->>M: Query products
    M-->>S: List of Products
    S-->>C: List of Products
    C->>C: Convert to ProductListItemView
    C->>V: Select products/list
    V-->>User: List HTML
    User->>C: GET /products/42
    C->>S: getPublishedProduct(42)
    S->>M: Find Product with id = 42
    M-->>S: Product
    S-->>C: Product
    C->>C: Convert to ProductDetailView
    C->>V: Select products/detail
    V-->>User: Detail HTML
~~~

Two requests can produce two different presentation structures, yet both rely on the same business Model and product retrieval rules.

## 5. Design Principles When Using One Model for Multiple Views

### 5.1. Keep Business Rules in the Model or Business Layer

Rules such as valid sale prices, product publication criteria, order quantity limits, or valid order statuses must be enforced in the business layer. If each View checks these conditions independently, different screens may yield conflicting results.

A View can show or hide buttons based on the received status to improve user experience. However, the actual operation must still be verified again by the Controller and business layer. Never treat hiding a button in the UI as a data protection mechanism.

### 5.2. Create Data Contracts Tailored to Each View

Not every View needs every attribute of the Model. Identify the minimum fields needed for each screen and create corresponding DTOs or ViewModels when the presentation structure differs from the business Model.

This reduces coupling between the UI and the business domain. When adding an internal field to `Product`, the list page's contract does not automatically change. When the detail page layout changes, the business Model does not need to hold layout-only attributes either.

### 5.3. Let the Controller Coordinate; Do Not Turn It Into Business Logic

The Controller should handle tasks at the HTTP boundary: reading path variables, query parameters, or form inputs; calling services; handling protocol-level outcomes; preparing attributes for the View; and selecting responses.

Operations that create, update, or delete data must go through the corresponding use case or service. The View only submits user requests and displays results. Never let each View mutate a local copy of the Model or access repositories directly.

### 5.4. Control Data Based on User Permissions

The same Model may serve both customers and administrators, yet the two groups do not necessarily have permission to see the same data. The service must check permissions and data scope before returning results. Projections for a View must omit sensitive or internal fields that the current user is not permitted to see.

For example, a customer page might display name, price, and stock status; an admin page might additionally show warehouse codes. Do not return the entire entity and rely on the template to hide sensitive fields.

### 5.5. Optimize Queries According to Display Needs

Sharing a Model does not mean every View must load all data. A list page should paginate and query only needed fields. A detail page can load additional related information when the user opens the page. For large lists, query-layer projections can reduce data fetched and avoid repeated-query issues like N+1.

If caching is used, account for user identity, permissions, filters, and presentation data type to prevent serving wrong data across contexts.

## 6. When Data Changes: Views Reflect One Consistent State

Suppose a product price changes from 100,000 VND to 120,000 VND. The update flow should go through the Controller and product-update use case. The service checks permissions, validates data, and applies business rules before saving.

After the change is saved successfully, subsequent requests to either the list page or detail page read the new state from the same data source. Each View formats the price according to its own layout, rather than maintaining an independent business value.

In applications with caches, search indexes, or asynchronously synced read replicas, Views may temporarily observe state at different points in time. In such cases, the architecture must clearly define consistency policies, cache refresh intervals, and stale-data handling. This is a system data-synchronization concern, not a reason for each View to own its own business rules.

## 7. Error-Prone Practices

| Practice | Consequence | Remedy |
|---|---|---|
| Duplicating business rules in each View | Different screens may handle the same scenario differently | Move rules to the Model or business service |
| Letting View access repositories directly | UI depends on storage; hard to control transactions and permissions | Have View receive data via Controller and service |
| Returning full entities to every View | Leaks internal fields; UI contract couples to domain structure | Use DTOs or projections tailored to needs |
| Creating a giant Model containing screen-specific fields for all screens | Model is hard to understand, hard to maintain, and driven by UI | Keep Model focused on business domain; separate presentation data |
| Creating independent data copies per View | Data easily drifts out of sync after updates | Share an authoritative data source |
| Checking permissions only by hiding UI elements | Users can still call endpoints directly | Enforce permissions in Controller, service, or security layer |
| Loading all relationships and fields for every screen | Wastes memory, increases latency, and can cause N+1 queries | Use pagination, projections, and use-case-specific queries |

Another note: do not force every screen into a single DTO just because they share one Model. Overly broad DTOs often end up with many null fields or display-control flags. When Views have distinctly different needs, separate projections are usually clearer and safer.

## 8. Testing the Relationship Between One Model and Multiple Views

This design can be verified at multiple levels:

1. **Testing Model and business logic:** confirm rules like pricing, publication status, and purchasability work accurately without depending on Views.
2. **Testing application service:** confirm the service returns the right data, applies filters, and enforces access permissions per use case.
3. **Testing Controller:** use MockMvc or an equivalent tool to confirm the list route picks the right View, the detail route picks the right View, and attributes are passed with the expected structure.
4. **Integration testing:** update a product and then read through both the list page and detail page to confirm both Views reflect the same business state.
5. **Security testing:** confirm unauthorized users cannot retrieve admin fields simply by calling endpoints directly.

A useful test scenario is changing a product's price, then calling both the list and detail endpoints. The expected result is that both responses reflect the same new price, even though one response may contain fewer fields than the other.

## 9. When to Add Dedicated Read Models or Projections?

For small systems, the Controller can map entities to DTOs directly. As the system grows, some screens may require aggregated data from multiple entities or specially optimized queries. At that point, dedicated query services, read models, or projections can be introduced.

For example, an admin overview screen might need total revenue, order counts by status, and low-stock product counts. This is aggregated read data and does not necessarily have to become a new business entity. A read model can be designed specifically to serve that query, while write rules remain enforced by the business Model and use cases.

What must be preserved is a clear boundary: read models serve reading needs; the business Model and use cases remain responsible for protecting the validity of changes. If read data is updated asynchronously, clearly document the latency and consistency guarantees that Views may observe.

## 10. Design Checklist

Before completing a feature with multiple Views, check:

- Do the Views reflect the same business concept and data source?
- Are business rules enforced centrally in the Model or appropriate service layer?
- Does each View receive only the fields it needs through a clear data contract?
- Does the Controller coordinate requests and choose Views without holding core business logic?
- Are access permissions verified on the server side before returning data or mutating state?
- Are queries paginated and avoiding unnecessary data loading?
- Do tests verify that multiple Views reflect changes consistently after an update?

When all these answers are clear, the application can expand with new Views without duplicating Models or business rules. That is the core benefit of the one-Model-serving-multiple-Views relationship in MVC: each presentation is free to serve user needs while business state and behavior remain consistent.
