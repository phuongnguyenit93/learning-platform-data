# Adding Forms and Separating Validation Concerns

This hands-on exercise builds an add-product form in an MVC web application using Spring MVC and Thymeleaf. Learners trace data from an HTML form into the Controller, through layers of checks, into a command, through the application service and domain model, and back into an appropriate response for the user.

A common mistake is cramming all checks into the Controller or relying solely on form annotations and assuming data is safe. In this exercise, each type of check has its own purpose and place:

- Binding checks whether HTTP data can be converted into Java types.
- Form validation checks whether input is complete and formatted properly for user submission.
- Domain invariants protect conditions that a valid Product must always satisfy.
- Business validation checks business context, such as whether an SKU is already in use.
- Authorization determines whether the user is permitted to add a product.
- Database constraints protect uniqueness even when two requests arrive concurrently.

These checks complement one another rather than replacing one another. The Controller coordinates the response; the application service and domain enforce behavior; the security layer controls permissions; and the database protects final consistency.

## 1. Context and Objectives

Suppose the application has a product catalog administration page. A user with the catalog administrator role opens the add-product page, enters details, and submits the form.

The form requires the following fields:

| Field | Meaning | Input Rules |
|---|---|---|
| name | Product name | Required, max 120 characters |
| sku | Stock keeping unit | Required, 4–20 alphanumeric/hyphen characters |
| price | Selling price | Required, greater than 0, max 2 decimal places |
| stock | Initial stock quantity | Required, integer 0 or greater |

Beyond input rules, the system has a business rule: the normalized SKU must be unique. Only users with catalog administration permissions may create products.

### 1.1. Expected Outcomes

1. Create a GET endpoint to display the form and a POST endpoint to accept the form.
2. Use a dedicated Form DTO instead of binding directly to the Entity.
3. Use Bean Validation for input checks.
4. Distinguish binding errors, form errors, domain invariants, and business validation.
5. Convert the Form DTO into an application command.
6. Return the form with errors attached to the appropriate fields.
7. Use Post/Redirect/Get on successful creation.
8. Protect endpoints with authorization and CSRF.
9. Write separate tests for Controller, application service, domain, and persistence.

### 1.2. Expected Processing Flow

~~~mermaid
flowchart TD
    A[GET /admin/products/new] --> B[Controller creates Form DTO]
    B --> C[Thymeleaf renders form]
    C --> D[User submits POST]
    D --> E[HTTP binding and type conversion]
    E --> F[Form validation]
    F -->|Errors| G[Return form + field errors]
    F -->|Valid| H[Controller creates command]
    H --> I[Application service]
    I --> J[Check duplicate SKU]
    J -->|Duplicate| G
    J -->|Not duplicate| K[Domain creates Product]
    K --> L[Repository adapter + unique constraint]
    L --> M[Redirect to list]
~~~

Authorization and CSRF are checked in the security filter before the Controller handles POST. A database unique constraint is still necessary because two requests may both pass the SKU check before either writes data.

## 2. Classifying Types of Checks

Before writing code, determine which boundary each condition belongs to.

| Check Type | Example | Where Executed | Typical Response |
|---|---|---|---|
| Binding/type conversion | Price string cannot convert to BigDecimal | Spring MVC binder | Field error in form |
| Form/input validation | Blank name, malformed SKU, non-positive price | Form DTO + Bean Validation | Return form |
| Domain invariant | Product cannot have non-positive price or negative stock | Domain model/value object | Reject object creation |
| Business validation | SKU already exists in catalog | Application service/domain policy | Business error attached to SKU |
| Authorization | User lacks catalog admin permission | Spring Security or policy | HTTP 403/login |
| CSRF protection | POST form missing valid token | Spring Security filter | HTTP 403 |
| Persistence constraint | Two concurrent requests create the same SKU | Database unique constraint | Adapter maps error to business error |

### 2.1. Binding Is Not Validation

If a user submits price=abc, Spring cannot convert that string into a BigDecimal. This is a type conversion error, occurring before Bean Validation checks @DecimalMin.

If a user submits price=0, type conversion succeeds, but the value violates @DecimalMin("0.01"). This is a validation error.

Both can appear in BindingResult, yet their causes and handling differ. You should not write code in the Controller to manually parse every field.

### 2.2. Form Validation Does Not Replace Domain Invariants

A Form DTO validates data arriving from a specific screen and provides user-friendly messages. Domain invariants protect valid state regardless of whether Product is created from a web form, REST API, file import, or background job.

For example, @DecimalMin("0.01") lets the user see an error on the price field. Yet Product must still reject non-positive prices if another caller bypasses the Controller.

### 2.3. Business Validation Differs from Format Checks

An SKU may match the format yet already be used by another product. A pattern only verifies string shape; the application must check uniqueness against current data.

Checking before saving improves user experience, while a unique constraint in the database protects against concurrent races. These two layers serve different purposes.

### 2.4. Authorization Is Not a Form Error

An unauthorized user should not be allowed to create a product merely because the form is valid. Hiding a button or omitting an admin link is not a security control. The server must enforce permissions on the request.

## 3. Designing Input Data

Do not bind directly to the Product Entity. Create a Form DTO containing only fields the user is permitted to enter.

~~~java
public class CreateProductForm {

    @NotBlank(message = "Product name must not be blank")
    @Size(max = 120, message = "Product name must be at most 120 characters")
    private String name;

    @NotBlank(message = "SKU must not be blank")
    @Pattern(
        regexp = "^[A-Za-z0-9-]{4,20}$",
        message = "SKU must be 4–20 letters, digits, or hyphens"
    )
    private String sku;

    @NotNull(message = "Selling price is required")
    @DecimalMin(
        value = "0.01",
        message = "Selling price must be greater than 0"
    )
    @Digits(
        integer = 10,
        fraction = 2,
        message = "Selling price supports at most 10 integer digits and 2 decimal places"
    )
    private BigDecimal price;

    @NotNull(message = "Stock quantity is required")
    @Min(value = 0, message = "Stock quantity must not be negative")
    private Integer stock;

    // Add getters and setters for the fields.
}
~~~

Use Integer instead of int for stock to distinguish a blank field (null) from the value 0. Use BigDecimal for money to avoid floating-point rounding errors.

### 3.1. Why Not Use the Entity as a Form DTO?

The Product Entity may contain an ID, moderation status, creation date, creator, or internal metadata. These fields are server-managed and must not be accepted arbitrarily from clients.

A Form DTO clearly restricts what users can submit. When the form changes, the persistence structure does not have to change with it.

### 3.2. Defining Normalization Rules

In this exercise, SKUs are case-insensitive. For instance, ab-1200 and AB-1200 are considered the same SKU.

Choose one consistent normalization rule:

- Trim leading and trailing whitespace.
- Convert letters to uppercase using Locale.ROOT.
- Perform uniqueness checks on the normalized value.
- Store the normalized value for consistent querying.

Do not check duplicate SKUs on an unnormalized string and then store a normalized string, as doing so can create logically duplicate records.

## 4. Creating the Form View

Create a template at templates/admin/products/new.html:

~~~html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Add Product</title>
</head>
<body>
<main>
    <h1>Add Product</h1>

    <form th:action="@{/admin/products}"
          th:object="${form}"
          method="post">

        <div>
            <label for="name">Product Name</label>
            <input id="name" type="text" th:field="*{name}">
            <p th:if="${#fields.hasErrors('name')}"
               th:errors="*{name}"></p>
        </div>

        <div>
            <label for="sku">SKU</label>
            <input id="sku" type="text" th:field="*{sku}">
            <p th:if="${#fields.hasErrors('sku')}"
               th:errors="*{sku}"></p>
        </div>

        <div>
            <label for="price">Selling Price</label>
            <input id="price" type="number" step="0.01"
                   th:field="*{price}">
            <p th:if="${#fields.hasErrors('price')}"
               th:errors="*{price}"></p>
        </div>

        <div>
            <label for="stock">Stock Quantity</label>
            <input id="stock" type="number" step="1"
                   th:field="*{stock}">
            <p th:if="${#fields.hasErrors('stock')}"
               th:errors="*{stock}"></p>
        </div>

        <button type="submit">Save product</button>
    </form>
</main>
</body>
</html>
~~~

th:object specifies the Form DTO as the binding target. th:field connects inputs to properties. th:errors displays errors for the right field. Use th:text/th:errors to render data as escaped text; never inject user messages as untrusted raw HTML.

When Spring Security and Thymeleaf integration are properly configured, POST forms using th:action can have a CSRF token inserted automatically. Inspect the rendered HTML and your project's actual configuration; do not disable CSRF just to get the form working.

## 5. Controller: Displaying the Form and Receiving POST

The Controller only handles HTTP, binding, calling the application service, and choosing a View or redirect.

~~~java
@Controller
@RequestMapping("/admin/products")
public class ProductAdminController {

    private final CreateProductUseCase createProduct;

    public ProductAdminController(CreateProductUseCase createProduct) {
        this.createProduct = createProduct;
    }

    @GetMapping("/new")
    public String newForm(Model model) {
        model.addAttribute("form", new CreateProductForm());
        return "admin/products/new";
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateProductForm form,
            BindingResult bindingResult,
            RedirectAttributes redirectAttributes) {

        if (bindingResult.hasErrors()) {
            return "admin/products/new";
        }

        try {
            createProduct.handle(new CreateProductCommand(
                form.getName(),
                form.getSku(),
                form.getPrice(),
                form.getStock()
            ));
        } catch (DuplicateSkuException exception) {
            bindingResult.rejectValue(
                "sku",
                "product.sku.duplicate",
                "This SKU is already in use"
            );
            return "admin/products/new";
        }

        redirectAttributes.addFlashAttribute(
            "successMessage",
            "Product created"
        );

        return "redirect:/admin/products";
    }
}
~~~

In this example, the Form DTO has getters/setters following JavaBean conventions. BindingResult must immediately follow the parameter annotated with @Valid so Spring binds binding and validation errors to the right object.

### 5.1. Why Return the Same View on Error?

When validation fails, the Controller returns admin/products/new. Spring preserves the Form DTO and BindingResult in the Model so the template renders entered values along with field-level errors.

You should not instantiate a fresh empty Form DTO in the error branch, because doing so wipes out what the user just entered.

### 5.2. Why Redirect on Success?

POST/Redirect/GET prevents resubmitting the create-product operation when the user refreshes the result page. A flash attribute is stored temporarily to display the notification on the target page.

Do not return the list View directly from POST if the application contract requires avoiding resubmission.

### 5.3. Handling Scoped Business Errors

A duplicate SKU is an error that can be attached to the sku field, so the Controller can turn it into a field error. Technical errors should not be caught broadly and displayed as input errors.

In larger projects, you can use @ControllerAdvice or a typed application result to map errors consistently. Keep mapping rules in one appropriate place instead of letting every Controller interpret exceptions differently.

## 6. Application Service and Domain Invariants

The application service enforces rules that depend on current context, such as whether an SKU already exists, and then asks the domain to create Product.

~~~java
public record CreateProductCommand(
    String name,
    String sku,
    BigDecimal price,
    int stock
) {}

public interface CreateProductUseCase {
    ProductId handle(CreateProductCommand command);
}

public interface ProductRepository {
    boolean existsBySku(ProductSku sku);
    void save(Product product);
}
~~~

A possible implementation:

~~~java
public class CreateProductService implements CreateProductUseCase {

    private final ProductRepository products;

    public CreateProductService(ProductRepository products) {
        this.products = products;
    }

    @Override
    public ProductId handle(CreateProductCommand command) {
        ProductSku sku = ProductSku.of(command.sku());

        if (products.existsBySku(sku)) {
            throw new DuplicateSkuException(sku);
        }

        Product product = Product.create(
            command.name(),
            sku,
            command.price(),
            command.stock()
        );

        products.save(product);
        return product.id();
    }
}
~~~

### 6.1. Normalizing SKU with a Value Object

~~~java
public record ProductSku(String value) {

    public ProductSku {
        if (value == null || value.isBlank()) {
            throw new InvalidProductSkuException();
        }

        value = value.trim().toUpperCase(Locale.ROOT);
        if (!value.matches("[A-Z0-9-]{4,20}")) {
            throw new InvalidProductSkuException();
        }
    }

    public static ProductSku of(String value) {
        return new ProductSku(value);
    }
}
~~~

The Value Object validates syntax after normalization so every source creating an SKU uses the same rules. The Form DTO still keeps @Pattern to provide friendly messages directly on the form; the two checks serve different purposes: one validates input feedback, the other protects domain values.

### 6.2. Domain Protecting Always-True Conditions

~~~java
public class Product {

    private final ProductId id;
    private final String name;
    private final ProductSku sku;
    private final BigDecimal price;
    private final int stock;

    private Product(
            ProductId id,
            String name,
            ProductSku sku,
            BigDecimal price,
            int stock) {
        this.id = id;
        this.name = name;
        this.sku = sku;
        this.price = price;
        this.stock = stock;
    }

    public static Product create(
            String name,
            ProductSku sku,
            BigDecimal price,
            int stock) {

        if (name == null || name.isBlank()) {
            throw new InvalidProductException("Product name is required");
        }
        if (price == null || price.signum() <= 0) {
            throw new InvalidProductException("Price must be greater than 0");
        }
        if (stock < 0) {
            throw new InvalidProductException("Stock must not be negative");
        }

        return new Product(
            ProductId.newId(),
            name.trim(),
            sku,
            price,
            stock
        );
    }
}
~~~

Domain invariants are the final barrier at the business model level. Even if a message listener or another API invokes the use case without going through the HTML form, Product still cannot be created in an invalid state.

## 7. Protecting Uniqueness Under Concurrent Requests

Checking existsBySku before saving returns a clear error, but it does not strictly guarantee uniqueness.

For example, two requests arrive nearly simultaneously:

1. Request A checks and sees the SKU does not exist.
2. Request B also checks and sees the SKU does not exist.
3. A saves successfully.
4. B attempts to save the same SKU.

Both pass the pre-write check. The database needs a unique constraint on the normalized SKU column.

Example SQL migration:

~~~sql
ALTER TABLE products
ADD CONSTRAINT uk_products_sku UNIQUE (sku);
~~~

The repository adapter or persistence layer catches the unique constraint violation and translates it into DuplicateSkuException. The Controller can return the form with an SKU error as shown in the example.

Never let DataIntegrityViolationException or raw SQL messages reach the user. At the same time, do not catch every database error and treat it as a duplicate SKU; map only the specific known constraint.

## 8. Authorization and CSRF

The add-product endpoint is restricted to users with catalog administration permissions. Permissions can be configured in Spring Security:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {

    http.authorizeHttpRequests(auth -> auth
        .requestMatchers("/admin/products/**")
            .hasRole("CATALOG_ADMIN")
        .anyRequest()
            .authenticated()
    );

    // Keep CSRF protection enabled for session-cookie forms.
    return http.build();
}
~~~

hasRole("CATALOG_ADMIN") typically checks for the ROLE_CATALOG_ADMIN authority. Actual configuration must align with how the application grants roles.

Points to verify:

- Unauthenticated users are redirected to login or receive 401 per configuration.
- Authenticated users lacking the role receive 403.
- Users with the valid role can open the form and submit POST.
- POST requests missing or using an invalid CSRF token are rejected.
- Hiding the admin link in the View is purely UX; the security layer must still protect the endpoint.

Do not use a field like canCreateProduct in the Form DTO as proof of authorization. Permissions must be determined from the server-authenticated identity.

## 9. Separating Tests by Responsibility

Do not write one giant test that simultaneously checks annotations, domain, database, and templates. Each test should verify one specific boundary.

### 9.1. Domain Unit Test

~~~java
@Test
void rejectsNonPositivePrice() {
    assertThatThrownBy(() ->
        Product.create(
            "Keyboard",
            ProductSku.of("KB-100"),
            new BigDecimal("0.00"),
            5
        )
    ).isInstanceOf(InvalidProductException.class);
}

@Test
void rejectsNegativeStock() {
    assertThatThrownBy(() ->
        Product.create(
            "Keyboard",
            ProductSku.of("KB-100"),
            new BigDecimal("100.00"),
            -1
        )
    ).isInstanceOf(InvalidProductException.class);
}
~~~

These two tests do not test Bean Validation. They verify that the domain forbids creating invalid states.

### 9.2. Application Service Unit Test

Use a fake repository to test the unique SKU rule:

~~~java
@Test
void rejectsDuplicateSkuBeforeSaving() {
    ProductRepository repository = new InMemoryProductRepository();
    repository.addSku(ProductSku.of("KB-100"));

    CreateProductService service = new CreateProductService(repository);

    assertThatThrownBy(() -> service.handle(new CreateProductCommand(
        "Keyboard",
        "kb-100",
        new BigDecimal("100.00"),
        5
    ))).isInstanceOf(DuplicateSkuException.class);

    assertThat(repository.savedProducts()).isEmpty();
}
~~~

This test verifies that the application normalizes the SKU, checks uniqueness, and does not save on duplicate. The fake repository needs to provide existsBySku, save, and saved products according to the project's contract.

### 9.3. Controller/MockMvc Test for Form Validation

~~~java
@Test
void returnsFormWhenInputValidationFails() throws Exception {
    mockMvc.perform(post("/admin/products")
            .with(user("catalog-admin").roles("CATALOG_ADMIN"))
            .with(csrf())
            .param("name", "")
            .param("sku", "!")
            .param("price", "0")
            .param("stock", "-1"))
        .andExpect(status().isOk())
        .andExpect(view().name("admin/products/new"))
        .andExpect(model().attributeHasFieldErrors(
            "form", "name", "sku", "price", "stock"
        ));

    verify(createProduct, never()).handle(any());
}
~~~

This test verifies that input errors are caught before calling the use case. It does not replace domain tests or application tests.

### 9.4. Controller Test for Binding Errors

Send a price that cannot be converted to BigDecimal:

~~~java
@Test
void returnsFormWhenPriceCannotBeConverted() throws Exception {
    mockMvc.perform(post("/admin/products")
            .with(user("catalog-admin").roles("CATALOG_ADMIN"))
            .with(csrf())
            .param("name", "Keyboard")
            .param("sku", "KB-100")
            .param("price", "not-a-number")
            .param("stock", "5"))
        .andExpect(status().isOk())
        .andExpect(view().name("admin/products/new"))
        .andExpect(model().attributeHasFieldErrors("form", "price"));

    verify(createProduct, never()).handle(any());
}
~~~

This is a binding/type conversion error. The value cannot convert to BigDecimal, so Bean Validation never receives a valid numeric value to check.

### 9.5. Controller Test for Business Errors

Stub the use case to throw DuplicateSkuException, then verify the error is attached to the sku field:

~~~java
@Test
void returnsFormWhenSkuAlreadyExists() throws Exception {
    when(createProduct.handle(any()))
        .thenThrow(new DuplicateSkuException(ProductSku.of("KB-100")));

    mockMvc.perform(post("/admin/products")
            .with(user("catalog-admin").roles("CATALOG_ADMIN"))
            .with(csrf())
            .param("name", "Keyboard")
            .param("sku", "KB-100")
            .param("price", "100.00")
            .param("stock", "5"))
        .andExpect(status().isOk())
        .andExpect(view().name("admin/products/new"))
        .andExpect(model().attributeHasFieldErrors("form", "sku"));
}
~~~

This test focuses on how the Controller translates a business error into form feedback. The duplicate SKU rule itself is tested separately in the application service test.

### 9.6. Security Tests

Separate authorization and CSRF into dedicated tests:

~~~java
@Test
void rejectsUserWithoutCatalogRole() throws Exception {
    mockMvc.perform(post("/admin/products")
            .with(user("reader").roles("READER"))
            .with(csrf())
            .param("name", "Keyboard"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(createProduct);
}

@Test
void rejectsPostWithoutCsrfToken() throws Exception {
    mockMvc.perform(post("/admin/products")
            .with(user("catalog-admin").roles("CATALOG_ADMIN"))
            .param("name", "Keyboard"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(createProduct);
}
~~~

These tests assume MockMvc is configured with the real Spring Security filter chain. If using standaloneSetup, configure the appropriate filters or use @SpringBootTest/@WebMvcTest to test security integration.

### 9.7. Persistence Integration Test

Test the unique constraint using an actual test database or Testcontainers:

- Save a product with SKU KB-100.
- Attempt to save a second product with the same normalized SKU.
- Verify the database rejects it.
- Verify the adapter maps the exact constraint to an application error.
- Verify the transaction does not leave behind partial records.

Do not use H2 to assume all constraint behaviors match the production database if the project relies on specific PostgreSQL/MySQL characteristics.

## 10. Step-by-Step Practice Scenario

Follow these steps in order. Each step should produce a verifiable outcome.

### Step 1: Create the Form DTO

- Create CreateProductForm.
- Add name, sku, price, and stock fields.
- Add corresponding Bean Validation constraints.
- Use BigDecimal for price and Integer for stock.
- Do not add ID, role, createdAt, or internal state.

**Outcome:** the Form DTO represents only user-permitted input data.

### Step 2: Create the Template

- Create the add-product page.
- Use th:object and th:field.
- Attach a label to each input.
- Display errors per field.
- Add a submit button.
- Use a POST form with CSRF protection.

**Outcome:** users can enter and submit all four fields.

### Step 3: Create the GET Endpoint

- Route GET /admin/products/new.
- Instantiate an empty Form DTO.
- Add the form to the Model under the name form.
- Return the admin/products/new template.

**Outcome:** opening the URL displays the form page without error.

### Step 4: Create the POST Endpoint

- Bind to the Form DTO using @ModelAttribute.
- Apply @Valid.
- Place BindingResult immediately after the Form DTO.
- If errors exist, return the same View.
- If valid, convert data into CreateProductCommand.

**Outcome:** binding/form errors do not invoke the use case.

### Step 5: Create the Domain Model

- Create ProductSku and normalization rules.
- Create the Product factory.
- Protect name, price, and stock invariants.
- Keep the domain unaware of Spring MVC or Thymeleaf.

**Outcome:** Product cannot be created in an invalid state even when callers bypass the form.

### Step 6: Create the Application Service

- Create CreateProductUseCase.
- Create CreateProductCommand.
- Check whether the SKU already exists.
- Create Product via the domain factory.
- Save via the ProductRepository port.

**Outcome:** uniqueness rules are checked in the application; the domain preserves invariants.

### Step 7: Add a Unique Constraint

- Create a migration with a unique constraint on the normalized SKU.
- In the persistence adapter, map the known constraint violation to DuplicateSkuException.
- Do not leak SQL or infrastructure exceptions to the Controller.

**Outcome:** uniqueness remains protected under concurrent requests.

### Step 8: Handle Errors and Redirect

- Duplicate SKU returns the form with an error on the sku field.
- Success redirects to the product list.
- Display a flash message on the target page.
- Do not catch all exceptions and return the same generic form error.

**Outcome:** responses clearly distinguish user errors from success.

### Step 9: Secure the Endpoint

- Require the CATALOG_ADMIN role.
- Keep CSRF protection enabled.
- Verify unauthorized users are rejected.
- Verify POST requests without a token are rejected.

**Outcome:** the form cannot be used without authorization.

### Step 10: Write Tests by Boundary

- Domain tests for invariants.
- Application tests for duplicate SKU.
- MockMvc tests for binding and form validation.
- MockMvc tests for business error mapping.
- Security tests for role and CSRF.
- Persistence integration tests for the unique constraint.

**Outcome:** each test group clearly targets a specific check type and protected responsibility.

## 11. Manual Testing Dataset

Use the following cases to test the form in a browser:

| Attempt | Name | SKU | Price | Stock | Expected Result |
|---|---|---|---:|---:|---|
| 1 | Mechanical Keyboard | KB-100 | 1250000.00 | 5 | Succeeds if SKU does not exist |
| 2 | Blank | KB-101 | 100.00 | 2 | Name error |
| 3 | Mouse | !@# | 100.00 | 2 | SKU format error |
| 4 | Mouse | MS-100 | 0 | 2 | Price error |
| 5 | Mouse | MS-101 | 100.00 | -1 | Stock error |
| 6 | Mouse | KB-100 | 100.00 | 2 | Duplicate SKU error |
| 7 | Mouse | MS-102 | abc | 2 | Price type conversion error |
| 8 | Mouse | MS-103 | 100.00 | blank | Required stock error |

The values in attempt 1 fit the declared @Digits limits. With up to 10 integer digits and 2 fractional digits, 1250000.00 is valid; do not enter thousand separators in a number input if the browser submits locale-incompatible strings.

Afterward, test the same form with an account lacking the admin role and test a POST without a CSRF token in automated tests. Do not rely on whether the submit button is hidden.

## 12. Acceptance Criteria

| Criterion | Passed When |
|---|---|
| Form GET | Add-product page renders with all four fields |
| Form binding | Valid values bind to the correct types |
| Form validation | Errors appear on the right fields and preserve entered data |
| Binding error | Non-convertible values are handled as form errors |
| Application validation | Duplicate SKUs are rejected before saving |
| Domain invariant | Non-positive prices and negative stock cannot create Product |
| Persistence | Database enforces a unique constraint on normalized SKU |
| Security | Only the catalog admin role can create products |
| CSRF | POST missing a token is rejected |
| Success | Successful product creation redirects via PRG |
| Testing | Separate tests exist for domain, application, MVC, security, and persistence |

## 13. Common Mistakes and How to Fix Them

### Placing BindingResult in the Wrong Position

If BindingResult is not placed immediately after the @Valid parameter, Spring may fail to attach errors to the right form. Place it right after the Form DTO.

### Binding Directly to the Entity

Clients can submit extra internal fields, or the application becomes coupled to persistence structure. Use a Form DTO containing only permitted input fields.

### Calling the Use Case Despite Form Errors

This passes invalid data to the application layer and produces confusing errors. Check bindingResult.hasErrors() before calling the use case.

### Relying Only on JavaScript Validation

Client checks can be bypassed. The server must still bind, validate, enforce business rules, and authorize.

### Checking Duplicate SKU Only via Pre-Save Query

Two concurrent requests can both observe that the SKU does not exist yet. Only a database unique constraint guarantees final uniqueness.

### Putting All Rules in the Controller

The Controller bloats and use cases become difficult to reuse from other APIs or jobs. Move business rules into application/domain layers.

### Catching Every Exception and Returning Form Errors

Database errors, timeouts, or bugs are not input errors. Map only known business exceptions; technical errors must be handled centrally and return a safe response.

### Disabling CSRF to Make Forms Work

This removes protection for session-cookie forms. Verify tokens and configure Thymeleaf/Spring Security properly.

### Testing Everything in One Integration Test

One large test makes it hard to pinpoint which boundary broke and is typically slow. Separate domain, application, MVC, security, and persistence tests; add integration tests to confirm real wiring.

## 14. Extensions

After completing the baseline requirements, choose one or more extensions:

1. Add a category field and verify the category exists.
2. Add product image upload, restrict MIME types and file size; do not trust client-sent file extensions.
3. Add product editing and handle optimistic locking when two admins update concurrently.
4. Add a generic error notice for system errors using ControllerAdvice.
5. Add localization for validation messages.
6. Add tests verifying untrusted data is escaped in HTML.
7. Add an audit record storing actorId and creation timestamp at the application boundary.
8. Add a REST API reusing CreateProductUseCase to prove business rules do not depend on the HTML Controller.

## Conclusion

The exercise is complete when the add-product form works and every type of check sits at its proper boundary. Binding and Bean Validation provide input error feedback; domain invariants keep Product valid; the application service checks SKU contextually; the database unique constraint guards against concurrent races; authorization and CSRF protect requests; and dedicated tests verify each contract. With responsibilities clearly separated, MVC delivers both a smooth form experience and safe server-side rules and data.
