# Navigation Between List, Detail, and Forms

In the **MODEL_VIEW_CONTROLLER** module, interaction flows describe how users move across screens and submit requests to work with data. A common web flow starts on a list page, opens a record on a detail page, and then navigates to a form to create, edit, or confirm an action. The Controller receives each request, invokes the appropriate business logic, and chooses the next View or response.

Good navigation helps users understand where they are, what they can do next, and how to return to their previous context. Technically, this flow requires meaningful URLs, appropriate HTTP methods, accurate presentation data, consistent error handling, and server-side access control.

## 1. Three Common Screen Types

A data management feature typically involves three screen types:

| Screen | Purpose | Typical Required Data |
| --- | --- | --- |
| **List** | Search, filter, sort, and select a record | Summary rows, filters, pagination, empty state |
| **Detail** | Inspect full information of one record | Identifier, attributes, status, and permitted actions |
| **Form** | Enter data to create or update | Initial values, input fields, options, validation errors, and hints |

These screens are typically linked together via URLs. For example, with an order resource:

| Action | Example URL | HTTP Method | Outcome |
| --- | --- | --- | --- |
| View list | **GET /orders** | GET | List View |
| View next page or filter | **GET /orders?page=2&status=OPEN** | GET | Filtered/paginated list |
| View details | **GET /orders/ORD-42** | GET | Detail View |
| Open create form | **GET /orders/new** | GET | Empty form |
| Create order | **POST /orders** | POST | Form errors or redirect |
| Open edit form | **GET /orders/ORD-42/edit** | GET | Pre-filled form |
| Update order | **POST /orders/ORD-42** | POST | Form errors or redirect |
| Open delete confirmation | **GET /orders/ORD-42/delete** | GET | Confirmation page |
| Delete order | **POST /orders/ORD-42/delete** | POST | Redirect to list or detail |

This is a URL convention usable with traditional HTML forms. REST APIs can use **PUT**, **PATCH**, and **DELETE** for updates or deletions. Standard HTML forms directly send only GET or POST; frameworks can support a hidden method field to map POST to other methods.

## 2. Flow from List to Detail

The list page helps users locate the record they want to inspect. Each row typically has a link to the detail page. Links should be URLs that can be opened directly, copied, bookmarked, and shared according to the application's access policy.

Thymeleaf template example:

~~~html
<table>
  <thead>
    <tr>
      <th>Order Number</th>
      <th>Status</th>
      <th>Total</th>
      <th></th>
    </tr>
  </thead>
  <tbody>
    <tr th:each="order : ${page.items}">
      <td th:text="${order.orderNumber}">ORD-42</td>
      <td th:text="${order.statusLabel}">Processing</td>
      <td th:text="${order.totalLabel}">500.000 ₫</td>
      <td>
        <a th:href="@{/orders/{id}(id=${order.id})}">View details</a>
      </td>
    </tr>
  </tbody>
</table>
~~~

When the user selects a row, the browser sends a GET request to the detail URL. The Controller retrieves data by identifier, verifies the user is permitted to view that resource, and passes the view model to the View.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant C as OrderController
    participant Q as OrderQuery
    participant V as View
    User->>Browser: Open order list
    Browser->>C: GET /orders
    C->>Q: Search orders by filters
    Q-->>C: List page data
    C->>V: List model
    V-->>Browser: List HTML and detail links
    User->>Browser: Select ORD-42
    Browser->>C: GET /orders/ORD-42
    C->>Q: Fetch details and check permissions
    Q-->>C: Detail data
    C->>V: Detail model
    V-->>Browser: Detail page HTML
~~~

Detail pages commonly provide actions such as back to list, edit, or delete. These actions should be displayed based on determined permissions and business state. Even if the UI hides a button, the corresponding endpoint must still check permissions upon receiving a request.

## 3. Preserving Context When Returning to the List

Users often open a record from a filtered list or while on page three. When returning, they may want to preserve search keywords, filters, sort order, and page number.

A simple approach is representing list context via query parameters:

~~~text
/orders?page=3&size=20&sort=createdAt,desc&status=OPEN&keyword=keyboard
~~~

When generating links to the detail page, relevant context can be carried along:

~~~html
<a th:href="@{/orders/{id}(
      id=${order.id},
      page=${criteria.page},
      size=${criteria.size},
      sort=${criteria.sort},
      status=${criteria.status},
      keyword=${criteria.keyword}
  )}">View details</a>
~~~

The detail page can construct a back-to-list link using the received parameters:

~~~html
<a th:href="@{/orders(
      page=${returnContext.page},
      size=${returnContext.size},
      sort=${returnContext.sort},
      status=${returnContext.status},
      keyword=${returnContext.keyword}
  )}">Back to list</a>
~~~

It is not always necessary to carry every query parameter. Preserve only parameters meaningful to user context; normalize values, bound sizes, and validate allowed sort/filter fields. If complex context must be stored, sessions or short reference tokens can be used, though lifetimes, multiple tabs, and URL shareability must be considered.

Never blindly trust an arbitrary return URL supplied by the client. If supporting a return URL parameter, restrict destinations to whitelisted internal paths to prevent open redirect vulnerabilities.

## 4. Pagination, Filtering, and Sorting as Part of Navigation

Lists can hold thousands of records. Pagination and filters help users locate data without loading everything at once.

- **Page and size:** determine position and rows per page. Server must enforce a maximum size.
- **Keyword:** search keyword. Clearly specify which fields are searched and how empty strings are handled.
- **Filter:** status, creation date, or data group. Invalid values must be handled per clear conventions.
- **Sort:** allow sorting only on supported fields; never concatenate arbitrary column names from requests directly into SQL.

Example Controller:

~~~java
@GetMapping
public String list(
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size,
        @RequestParam(required = false) String status,
        @RequestParam(required = false) String keyword,
        Model model) {

    int safePage = Math.max(page, 0);
    int safeSize = Math.min(Math.max(size, 1), 100);
    OrderSearchCriteria criteria =
            new OrderSearchCriteria(safePage, safeSize, status, keyword);

    model.addAttribute("page", orderQuery.search(criteria));
    model.addAttribute("criteria", criteria);
    return "orders/list";
}
~~~

In real applications, validate `status` and `sort` values against allowed whitelists, normalize keywords per search rules, and retain filters when changing pages. Prevent arbitrary parameters from altering queries or accessing out-of-scope data.

## 5. From List/Detail to the Create Form

From the list page or navigation bar, users can select **Create Order**. A GET request opens an empty form and may load supporting data such as product lists, shipping methods, or saved addresses.

~~~mermaid
sequenceDiagram
    actor User as User
    participant B as Browser
    participant C as Controller
    participant A as Use case / service
    participant V as Form View
    User->>B: Select Create Order
    B->>C: GET /orders/new
    C->>A: Fetch form supporting data
    A-->>C: Catalogs and options
    C->>V: Empty form and supporting data
    V-->>B: Form HTML
    User->>B: Enter data and submit
    B->>C: POST /orders
    C->>A: Create order
    A-->>C: Processing result
    C-->>B: Redirect or re-render form
~~~

Example Controller opening the form:

~~~java
@GetMapping("/new")
public String newForm(Model model) {
    model.addAttribute("form", new OrderForm());
    model.addAttribute("products", productQuery.listAvailable());
    return "orders/new";
}
~~~

The View uses form data to render input fields. Supporting data such as the product list must also be supplied when re-rendering a form with errors; otherwise, users may lose options needed to fix their submission.

## 6. Submitting the Form and Handling Validation

When the user submits the form, the Controller receives the request, binds data, and validates format at the web boundary. Business conditions—such as whether products are still for sale or whether the order can be created in its current state—must be checked in the use case or Model.

Example:

~~~java
@PostMapping
public String create(
        @Valid @ModelAttribute("form") OrderForm form,
        BindingResult errors,
        Model model,
        RedirectAttributes redirectAttributes) {

    if (errors.hasErrors()) {
        model.addAttribute("products", productQuery.listAvailable());
        return "orders/new";
    }

    OrderId id = placeOrder.execute(form.toCommand());
    redirectAttributes.addFlashAttribute(
            "notice", "Order created.");
    return "redirect:/orders/" + id.value();
}
~~~

If validation fails, the Controller re-renders the form along with errors and entered data. Upon success, the Controller redirects to the detail page. The **Post/Redirect/Get (PRG)** pattern ensures refreshing the result page does not automatically re-submit the prior POST.

Do not rely solely on browser-side validation. Requests can be sent directly or altered, so the server must re-validate data and authorization. State-changing forms must include CSRF protection per the framework's mechanism.

## 7. From Detail to the Edit Form

The edit form must be populated with the record's current data. When a user opens **Edit**, the Controller loads the record, verifies permissions and whether current state allows editing, and maps relevant fields into a form object.

~~~java
@GetMapping("/{id}/edit")
public String editForm(@PathVariable String id, Model model) {
    OrderEditData data = orderQuery.getEditableData(id);
    model.addAttribute("form", OrderForm.from(data));
    model.addAttribute("products", productQuery.listAvailable());
    return "orders/edit";
}
~~~

Upon form submission, the Controller invokes the update use case:

~~~java
@PostMapping("/{id}")
public String update(
        @PathVariable String id,
        @Valid @ModelAttribute("form") OrderForm form,
        BindingResult errors,
        Model model,
        RedirectAttributes redirectAttributes) {

    if (errors.hasErrors()) {
        model.addAttribute("products", productQuery.listAvailable());
        return "orders/edit";
    }

    updateOrder.execute(id, form.toCommand());
    redirectAttributes.addFlashAttribute(
            "notice", "Order updated.");
    return "redirect:/orders/" + id;
}
~~~

If the record was modified by someone else or its state no longer permits editing, the use case must detect the conflict and the Controller translates the outcome into an appropriate notice or response. Optimistic locking/versioning can prevent overwriting newer changes.

## 8. Deletion and Action Confirmation

Deletion is typically difficult to undo. A clear flow may include:

1. The user selects Delete on the detail page.
2. GET opens a confirmation page showing the exact record to be deleted.
3. The user confirms via a POST form.
4. The Controller invokes the delete use case, checking permissions and business rules.
5. On success, the Controller redirects to the list or an appropriate destination page.

Never use GET to perform deletion or any state-changing operation. GET can be invoked automatically by browsers, crawlers, or intermediaries. State mutations require appropriate HTTP methods and CSRF protection.

Example confirmation form:

~~~html
<h1>Confirm Order Deletion</h1>
<p>Are you sure you want to delete order <span th:text="${page.orderNumber}">ORD-42</span>?</p>
<form th:action="@{/orders/{id}/delete(id=${page.id})}" method="post">
  <button type="submit">Confirm delete</button>
  <a th:href="@{/orders/{id}(id=${page.id})}">Cancel</a>
</form>
~~~

With Spring Security, CSRF tokens are typically injected automatically when using proper Thymeleaf/Spring Security integration; if building forms manually or using another mechanism, ensure the token is included as configured. Hiding delete buttons in the View never replaces authorization checks in the use case or endpoint.

## 9. Navigation Flow Overview

The diagram below illustrates the screens and main transitions of an order management feature:

~~~mermaid
flowchart TD
    L["Order List"] -->|Select row| D["Order Detail"]
    L -->|Create new| N["Create Order Form"]
    D -->|Edit| E["Edit Form"]
    D -->|Delete| X["Delete Confirmation"]
    N -->|Valid POST| S["Created Successfully"]
    N -->|Validation error| N
    E -->|Valid POST| U["Updated Successfully"]
    E -->|Validation error| E
    X -->|Confirmed POST| R["Deleted Successfully"]
    S --> D
    U --> D
    R --> L
    D -->|Back, preserve filters| L
~~~

Arrows depict common navigation actions and outcomes. In real applications, each request still needs data validation, access checks, and resource state checks. Users may also visit a URL directly without first passing through the list page.

## 10. URLs, State, and Browser History

URLs should describe the current resource or screen clearly enough that users can reload the page, open it in a new tab, or share it when permitted.

- Use path variables for resource identifiers, e.g., **/orders/ORD-42**.
- Use query parameters for shareable state such as filters, pagination, and sorting.
- Never place passwords, secret tokens, or sensitive personal data in URLs.
- When redirecting after POST, redirect to a GET URL that can be reloaded safely.
- The browser back button is part of navigation history; pages must behave sensibly when reloaded or visited directly.

Do not assume users always follow the exact screen sequence. Someone may bookmark a detail URL and open it directly another day, or open two records in two tabs. Therefore, each request must independently load required data and verify permissions instead of relying on state set only during a prior request.

## 11. Security in Navigation Flows

Navigating between list, detail, and forms creates several checkpoints requiring control:

- **Authentication and resource-based authorization:** when receiving an order ID, the server must verify the user is allowed to view, edit, or delete that exact order. Knowing an ID does not grant access.
- **Preventing IDOR:** do not merely verify the user is logged in; check ownership or access permissions per record. Returning 404 instead of 403 may be used under some policies to conceal resource existence.
- **CSRF:** state-changing requests require tokens or equivalent protection.
- **Never mutate state via GET:** detail links can use GET; delete or update forms must send state-changing requests.
- **Validate redirects:** if supporting a return URL parameter, permit only verified destinations.
- **Validate form data on the server:** do not trust prices, statuses, permissions, or referenced IDs simply because they came from a hidden HTML field.

These checks must reside on the server and in the appropriate business layer. The View supports UX by presenting only actions the user can perform.

## 12. Testing Navigation Flows

Testing individual pages in isolation is not enough. Test transitions between pages and the response of each operation:

| Scenario | What to Verify |
| --- | --- |
| Open list and select a record | Link uses right ID, detail page loads right data |
| Filter, open detail, and return | Filters, sorting, and pagination are preserved as designed |
| Open create form and submit valid data | Right resource created and redirected to logical URL |
| Submit invalid form | Form re-rendered, errors shown, inputs preserved |
| Open edit form | Form holds current values and supporting data |
| Update when data changed concurrently | Conflict handled without silently overwriting |
| Delete a record | GET only opens confirmation; POST executes deletion |
| Access someone else's ID | Server rejects per policy without leaking data |
| Open detail URL directly | Request independently loads data and checks permissions |
| Refresh after successful form submit | Does not re-send POST per PRG pattern |

Controllers can be tested using `MockMvc` or equivalent tools to verify URLs, statuses, View names, model attributes, and redirects. Integration tests should go through the template rendering framework and verify data renders properly in HTML.

## 13. Process for Designing a Feature's Navigation Flow

When designing a new data management feature, clarify these points:

1. Identify required screens: list, detail, create, edit, confirmation, or result.
2. Define URLs and HTTP methods for each action; use GET for reads and state-changing methods for writes.
3. Define inputs, view models, and supporting data required for each View.
4. Determine how context such as filters, pagination, and sorting is preserved across transitions.
5. Specify outcomes for success, validation error, not found, conflict, and access denial.
6. Choose render, redirect, or response body appropriate for the client type.
7. Enforce per-resource authorization and protect state-changing requests.
8. Write tests covering both normal paths and error branches, including direct URL access.

For example, in a product management feature, the list page provides category filtering; the detail page displays info and an edit button; the edit form is populated with current data; and upon saving successfully, the Controller redirects to detail. If a product is discontinued and certain fields can no longer be edited, the use case returns an appropriate outcome and the Controller directs the user to a notice or guided form.

## Conclusion

Navigation between list, detail, and forms is a purposeful sequence of requests. Lists help locate resources, details present a single resource, and forms capture data to create or modify resources. The Controller coordinates these steps, selects Views or redirects, preserves needed context, and maps errors; the server validates permissions and rules on every request. When URLs, data, and responses stay consistent, users can move through an MVC application predictably and safely.
