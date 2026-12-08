# Testing Controllers with Test Doubles

## 1. Why replace dependencies when testing a Controller?

In the Model–View–Controller architecture, the Controller receives HTTP requests, transforms input data, invokes use cases, and chooses the response or View. A Controller typically depends on a Service, Mapper, Facade, or another orchestration component. Testing the Controller against the entire live system may require starting a database, connecting to external services, or preparing extensive data unrelated to the HTTP behavior under test.

Replacing dependencies (test doubles) allows testing the Controller within a narrow, controlled scope. Tests can supply a simulated Service that returns deterministic results, then verify that the Controller:

- Accepts the right HTTP method, URL, path variables, query parameters, and request body.
- Converts input data into the objects required by the use case.
- Invokes the right use case on the valid branch.
- Does not invoke business logic when binding or validation fails.
- Places the right data into the Model or response body.
- Selects the right View, redirect, status code, and headers.
- Maps errors according to the contract expected by clients.

The goal is to verify the Controller's HTTP contract and orchestration responsibility. Business rules, SQL queries, and external service behaviors belong in separate tests at their corresponding layers.

## 2. The boundary under test

For a book detail request, the flow can be divided as follows:

~~~mermaid
sequenceDiagram
    participant T as Controller Test
    participant M as MockMvc
    participant C as BookController
    participant S as BookService (mock)
    participant V as View Mapper (mock)
    T->>M: GET /books/{id}
    M->>C: Bind path variable and invoke handler
    C->>S: getById(id)
    S-->>C: Simulated Book
    C->>V: toDetail(book)
    V-->>C: BookDetailView
    C-->>M: View name and Model
    M-->>T: HTTP status, view, model
~~~

In the test, `BookService` and `BookViewMapper` are replaced with mocks or fakes. MockMvc constructs a simulated request and runs it through the Spring MVC infrastructure configured in the test. No real database is needed to verify whether the Controller places the expected data into the View.

Controllers should not instantiate dependencies with `new` inside handlers. Constructor injection declares required dependencies explicitly and enables tests to supply substitute implementations:

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final BookService bookService;
    private final BookViewMapper viewMapper;

    public BookController(
            BookService bookService,
            BookViewMapper viewMapper) {
        this.bookService = bookService;
        this.viewMapper = viewMapper;
    }
}
~~~

With this constructor, the application injects real Services at runtime while tests can inject mocks or fakes. If the Controller calls `new BookService(...)` internally, replacing the Service becomes difficult and tests are easily dragged into infrastructure details.

## 3. Types of test doubles

A test double is an object that substitutes for a real dependency during testing. Common types serve distinct purposes:

| Type | Purpose | Example |
|---|---|---|
| Dummy | Passed in to fill parameters but unused by the test | An empty collaborator for a branch that never calls it |
| Stub | Returns fixed data to drive test scenarios | `getById(id)` always returns a prepared `Book` |
| Mock | Allows configuring behavior and verifying interactions | Verifying the Service is not called when the form has errors |
| Fake | Simple implementation with limited real behavior | Repository storing data in a `Map` |
| Spy | Wraps a real object to observe certain calls | Tracking a real mapper in a special case |

Mockito can create mocks and spies; a mock configured to return data also acts as a stub in tests. Fakes are usually custom classes written by the development team.

You do not need to mock every dependency. If a plain Java mapper is simple and stable, you can use its real implementation. When verifying the Controller–Service contract, mocking the Service is usually sufficient. Fakes are helpful when reusable stateful storage behavior is needed without relying on a database.

### When to use a mock vs. a fake?

Use a mock when the test needs to control a call's return value or verify a critical interaction—for example, ensuring `BookService.create` is never invoked when a form is invalid.

Use a fake when the test benefits from a lightweight stateful implementation—for example, an `InMemoryBookRepository` enabling a Service to read and write in memory. Fakes allow testing multiple use cases without configuring numerous `when` statements.

Avoid deeply mocking an entire object graph. Tests become brittle because they couple to call ordering or internal structure while still failing to test the HTTP contract.

## 4. Preparing the Controller and DTOs for examples

The examples below use an HTML-rendering Controller with two behaviors: displaying book details and handling a book creation form.

Form DTO:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public class CreateBookForm {
    @NotBlank(message = "Title cannot be blank")
    @Size(max = 200, message = "Title must be at most 200 characters")
    private String title;

    @NotBlank(message = "ISBN cannot be blank")
    private String isbn;

    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getIsbn() { return isbn; }
    public void setIsbn(String isbn) { this.isbn = isbn; }
}
~~~

View Model and command:

~~~java
import java.util.UUID;

public record BookDetailView(
        UUID id,
        String title,
        String isbn
) {}

public record CreateBookCommand(String title, String isbn) {}
~~~

The service and mapper represent the contracts consumed by the Controller:

~~~java
import java.util.UUID;

public interface BookService {
    Book getById(UUID id);
    Book create(CreateBookCommand command);
}

public interface BookViewMapper {
    BookDetailView toDetail(Book book);
}
~~~

`Book` represents the domain type defined in the application. Controller tests do not need to know how the Entity is persisted; they only need a sample `Book` instance to configure mocks.

Controller:

~~~java
import jakarta.validation.Valid;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.validation.BindingResult;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;

@Controller
@RequestMapping("/books")
public class BookController {
    private final BookService bookService;
    private final BookViewMapper viewMapper;

    public BookController(
            BookService bookService,
            BookViewMapper viewMapper) {
        this.bookService = bookService;
        this.viewMapper = viewMapper;
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable UUID id, Model model) {
        Book book = bookService.getById(id);
        model.addAttribute("book", viewMapper.toDetail(book));
        return "books/detail";
    }

    @GetMapping("/new")
    public String newForm(Model model) {
        model.addAttribute("form", new CreateBookForm());
        return "books/form";
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateBookForm form,
            BindingResult errors) {
        if (errors.hasErrors()) {
            return "books/form";
        }

        bookService.create(
                new CreateBookCommand(form.getTitle(), form.getIsbn()));
        return "redirect:/books";
    }
}
~~~

The Controller solely translates requests into commands, invokes the Service, and prepares the View. It does not contain SQL queries or decide business rules such as whether an ISBN is unique.

## 5. Testing handler methods directly

The simplest approach is instantiating the Controller via its constructor and calling its Java methods directly. This suits testing pure coordination logic, such as verifying the mapper is invoked and the model contains expected attributes.

~~~java
@Test
void detailAddsMappedViewModel() {
    BookService service = mock(BookService.class);
    BookViewMapper mapper = mock(BookViewMapper.class);
    Book book = testBook();
    BookDetailView detail = new BookDetailView(
            UUID.fromString("11111111-1111-1111-1111-111111111111"),
            "Core Java",
            "9780132350884");
    UUID id = detail.id();

    when(service.getById(id)).thenReturn(book);
    when(mapper.toDetail(book)).thenReturn(detail);

    BookController controller = new BookController(service, mapper);
    ExtendedModelMap model = new ExtendedModelMap();

    String viewName = controller.detail(id, model);

    assertEquals("books/detail", viewName);
    assertEquals(detail, model.getAttribute("book"));
    verify(service).getById(id);
    verify(mapper).toDetail(book);
}
~~~

The example requires JUnit, Mockito, and Spring's `ExtendedModelMap` imports. `testBook()` is a test factory creating a valid `Book`. Because the handler is called directly, the test does not verify routing, path variable conversion, binding, validation, filters, HTTP status, or serialization. This is a unit test for a Controller method, not a full endpoint test.

## 6. Using MockMvc with standaloneSetup

`MockMvc` dispatches simulated requests through Spring MVC without booting the full ApplicationContext. `standaloneSetup` registers the Controller directly and lets you attach required validators, controller advice, converters, or interceptors.

Example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.model;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.view;

import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.ui.ExtendedModelMap;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.validation.beanvalidation.LocalValidatorFactoryBean;

@ExtendWith(MockitoExtension.class)
class BookControllerStandaloneTest {
    @Mock
    BookService bookService;

    @Mock
    BookViewMapper viewMapper;

    MockMvc mvc;
    LocalValidatorFactoryBean validator;

    @BeforeEach
    void setUp() throws Exception {
        BookController controller =
                new BookController(bookService, viewMapper);
        validator = new LocalValidatorFactoryBean();
        validator.afterPropertiesSet();

        mvc = MockMvcBuilders.standaloneSetup(controller)
                .setValidator(validator)
                .build();
    }

    @AfterEach
    void tearDown() throws Exception {
        validator.destroy();
    }

    @Test
    void getDetailReturnsViewAndModel() throws Exception {
        UUID id = UUID.fromString(
                "11111111-1111-1111-1111-111111111111");
        Book book = testBook();
        BookDetailView detail = new BookDetailView(
                id, "Core Java", "9780132350884");

        given(bookService.getById(id)).willReturn(book);
        given(viewMapper.toDetail(book)).willReturn(detail);

        mvc.perform(get("/books/{id}", id))
                .andExpect(status().isOk())
                .andExpect(view().name("books/detail"))
                .andExpect(model().attribute("book", detail));
    }
}
~~~

The example uses the Mockito extension, Spring Test, and `LocalValidatorFactoryBean`; it requires static imports for `get`, `status`, `view`, and `model`, along with the corresponding JUnit/Mockito/Spring imports. If a test does not require validation, the validator can be omitted. With `standaloneSetup`, MVC components are not pulled automatically from the application configuration; you must explicitly register what the test needs, such as `@ControllerAdvice`, formatters, converters, validators, or interceptors.

### Testing path variables and conversion errors

Because MockMvc dispatches requests through Spring MVC, tests can verify UUID conversion from the URL. For example:

~~~java
mvc.perform(get("/books/{id}", id))
        .andExpect(status().isOk())
        .andExpect(view().name("books/detail"));

mvc.perform(get("/books/not-a-uuid"))
        .andExpect(status().isBadRequest());
~~~

The response for a malformed UUID depends on the exception resolver and application configuration; if the project customizes error handling, assert the status/body or error page according to the actual contract. Do not assume `standaloneSetup` shares the full configuration of the running application.

## 7. Using @WebMvcTest for MVC slice testing

In Spring Boot, `@WebMvcTest(BookController.class)` creates an ApplicationContext scoped to the selected MVC components. The Controller, MVC infrastructure, and related web components are configured, while Services and Mappers are typically replaced with mocks.

With Spring Framework 6.2+ and Spring Boot 3.4+, `@MockitoBean` can register mock beans in the context:

~~~java
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.model;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.view;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(BookController.class)
class BookControllerWebTest {
    @Autowired
    MockMvc mvc;

    @MockitoBean
    BookService bookService;

    @MockitoBean
    BookViewMapper viewMapper;

    @Test
    void detailReturnsMappedView() throws Exception {
        UUID id = UUID.fromString(
                "11111111-1111-1111-1111-111111111111");
        Book book = testBook();
        BookDetailView detail = new BookDetailView(
                id, "Core Java", "9780132350884");

        given(bookService.getById(id)).willReturn(book);
        given(viewMapper.toDetail(book)).willReturn(detail);

        mvc.perform(get("/books/{id}", id)
                        .with(user("librarian").authorities(
                                new SimpleGrantedAuthority("BOOK_VIEW"))))
                .andExpect(status().isOk())
                .andExpect(view().name("books/detail"))
                .andExpect(model().attribute("book", detail));

        verify(bookService).getById(id);
        verify(viewMapper).toDetail(book);
    }
}
~~~

The example assumes the application uses Spring Security and the endpoint requires the `BOOK_VIEW` authority; `SimpleGrantedAuthority` and static `user` must be imported. If the project does not enable security filters in the test slice, the request post-processor can be omitted. When security is enabled, tests must supply an appropriate principal and authorities; never disable all filters and conclude the endpoint is protected.

In older Spring Boot versions before `@MockitoBean`, use `@MockBean` according to the corresponding version. `@MockBean` was deprecated in Spring Boot 3.4 in favor of Spring Framework's bean override mechanism.

### When to choose standaloneSetup vs. @WebMvcTest?

| Criterion | `standaloneSetup` | `@WebMvcTest` |
|---|---|---|
| Initialization | Manually registers the Controller | Spring boots an MVC slice in context |
| Dependencies | Manually passed as mocks/fakes into constructor | Registered as mock beans in context |
| MVC configuration | Must explicitly attach validators, advice, converters | Uses slice configuration and imported configs |
| Security/filters | Does not automatically mirror production filter chain; must configure explicitly | Can load security configuration into the slice |
| Speed | Usually lightweight and fast | Heavier, but closer to real Spring MVC configuration |
| Best suited for | Focused testing of one Controller with minimal setup | Verifying mapping, binding, validation, advice, and MVC configuration |

Choose the approach matching what you want to prove. There is no reason to use `@SpringBootTest` for every Controller test.

## 8. Testing GET: data placed into the Model

For a detail page, tests should verify:

- The HTTP method and URL map to the right handler.
- Path variables are converted to expected types.
- The Service is called with the corresponding ID.
- The Mapper builds the appropriate View Model.
- The Controller adds the View Model under the exact attribute name.
- The Controller returns the expected View name.

Example:

~~~java
mvc.perform(get("/books/{id}", id)
                .with(user("librarian").authorities(
                        new SimpleGrantedAuthority("BOOK_VIEW"))))
        .andExpect(status().isOk())
        .andExpect(view().name("books/detail"))
        .andExpect(model().attributeExists("book"))
        .andExpect(model().attribute("book", detail));
~~~

There is no need to verify every internal call if the HTTP outcome and Model already prove the contract. However, verifying the Service was called with the right ID is useful when the Controller is responsible for converting path variables or query parameters.

## 9. Testing POST: validation and not calling the Service

The Controller must stop before invoking business logic if input data is invalid. This is where mocks shine: the test verifies the Service is never called.

~~~java
@Test
void invalidFormReturnsFormAndDoesNotCallService() throws Exception {
    mvc.perform(post("/books")
                    .with(user("librarian").authorities(
                            new SimpleGrantedAuthority("BOOK_CREATE")))
                    .with(csrf())
                    .param("title", "   ")
                    .param("isbn", "9780132350884"))
            .andExpect(status().isOk())
            .andExpect(view().name("books/form"))
            .andExpect(model().attributeHasFieldErrors(
                    "form", "title"));

    verifyNoInteractions(bookService);
}
~~~

The example requires static imports for `post`, `status`, `view`, `model`, `csrf`, `user`, and Mockito's `verifyNoInteractions`. `@WebMvcTest` requires a Bean Validation provider on the classpath, usually pulled in by the application's validation dependency. `BindingResult` in the Controller holds errors bound to `form`; templates can render them with Thymeleaf's `th:errors`.

This test does not verify whether the Service rejects bad data. It verifies that the Controller does not call the Service when input validation has already failed. Services and Models need separate unit tests for invariants and business rules.

### Testing type conversion errors during binding

If a form has a `LocalDate` field, send an invalid string to verify conversion errors are handled per contract:

~~~java
mvc.perform(post("/books")
                .with(user("librarian").authorities(
                        new SimpleGrantedAuthority("BOOK_CREATE")))
                .with(csrf())
                .param("publishedDate", "not-a-date"))
        .andExpect(status().isOk())
        .andExpect(view().name("books/form"));

verifyNoInteractions(bookService);
~~~

This example assumes the Form DTO has a `publishedDate` property of type `LocalDate` and the handler returns the form on binding errors. When designing tests, supply other required fields if the template or mapper expects them; keep assertions focused on the field under test.

## 10. Testing valid POST and redirect

When data is valid, the Controller converts the Form DTO into a command, invokes the Service, and returns a redirect following Post/Redirect/Get:

~~~java
@Test
void validFormCallsServiceAndRedirects() throws Exception {
    mvc.perform(post("/books")
                    .with(user("librarian").authorities(
                            new SimpleGrantedAuthority("BOOK_CREATE")))
                    .with(csrf())
                    .param("title", "Core Java")
                    .param("isbn", "9780132350884"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/books"));

    ArgumentCaptor<CreateBookCommand> commandCaptor =
            ArgumentCaptor.forClass(CreateBookCommand.class);
    verify(bookService).create(commandCaptor.capture());
    assertEquals("Core Java", commandCaptor.getValue().title());
    assertEquals("9780132350884", commandCaptor.getValue().isbn());
}
~~~

The example requires importing `ArgumentCaptor` and `assertEquals`. Mockito verifies the command was constructed accurately from form fields. Avoid verifying the exact order of every call unless ordering is part of the contract; prioritize verifying data and response outcomes.

For handlers using `RedirectAttributes`, verify the redirect URL and flash attributes in MockMvc with `flash().attribute(...)` when testing the POST request directly. If the redirect leads to a subsequent GET request, tests can perform a separate GET and verify the rendered content.

## 11. Testing errors and exception handlers

Controllers often rely on `@ControllerAdvice` to convert business errors into error pages or API responses. In slice tests, make sure the relevant advice is loaded. If it is not picked up automatically by component scanning, import the advice or register it in `standaloneSetup`.

For an API, verify:

- Business exceptions map to the expected status code, such as `409 Conflict`.
- The response body contains a stable error code and safe message.
- No stack trace, SQL query, or internal class name is returned.
- Headers and content type match the contract.

For HTML, assert the error View name, HTTP status, and message Model attributes. Never just check that the Controller throws an exception; verify the actual response received by clients.

Example configuring `standaloneSetup` with advice:

~~~java
mvc = MockMvcBuilders.standaloneSetup(controller)
        .setControllerAdvice(new PageExceptionHandler())
        .setValidator(validator)
        .build();
~~~

The advice must be instantiated with its dependencies, if any. With `@WebMvcTest`, use `@Import(PageExceptionHandler.class)` to include the advice in the slice.

## 12. Testing authorization and CSRF

In applications using Spring Security, Controller tests should verify both permitted and rejected requests according to the security configuration.

- Unauthenticated requests may redirect to the login page or return `401`, depending on the application type.
- Authenticated users lacking required authorities must be rejected, typically with `403`.
- State-changing POST requests missing a CSRF token must be rejected when CSRF protection is enabled.
- Authorized users must pass through the Controller and receive the appropriate response.

Spring Security Test provides request post-processors such as `user(...)`, `jwt()`, or `authentication(...)` depending on the authentication mechanism, along with `csrf()` for state-changing requests. Tests must reflect the real configuration; never set `addFilters = false` and treat it as proof that security works.

Object-level authorization—such as allowing users to edit only books within their own tenant—generally needs Service/policy tests plus an integration test through the endpoint. A Controller test with a mocked Service can only verify that the request is forwarded; it cannot prove the object-level policy is enforced when the Service has been replaced.

## 13. @WebMvcTest, @SpringBootTest, and test layers

Spring Boot annotations cover different scopes:

| Testing approach | Scope | Used to prove |
|---|---|---|
| Direct handler invocation | A single Java method | Simple orchestration logic, Model attributes |
| `MockMvcBuilders.standaloneSetup` | Controller and manually registered MVC components | Basic mapping/binding and responses under selected test setup |
| `@WebMvcTest` | MVC slice inside a Spring context | Request mapping, conversion, validation, advice, and security within the slice |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Broader ApplicationContext, using real beans | Integration of Controller with Service, persistence, and application configuration |

Broader tests verify more real configuration, but run slower and require more infrastructure. Maintain many small tests for logic and MVC slices, alongside targeted integration tests for critical flows.

Do not use `@SpringBootTest` merely to check a View name or status code when `@WebMvcTest` suffices. Likewise, do not conclude that production configuration works based solely on standalone tests, because standalone setups do not automatically load all application filters, converters, advice, and interceptors.

## 14. What not to mock in Controller tests

Do not replace the Controller itself with a mock and send requests through MockMvc. Doing so skips Controller logic and proves nothing about the endpoint.

Do not mock `Model`, `BindingResult`, or framework objects in MockMvc tests. Letting Spring instantiate them ensures tests verify how the framework binds data and records errors.

Do not mock plain data types such as UUIDs, record DTOs, or enums. Creating real values keeps tests readable and realistic.

Do not mock the database in integration tests when the goal is to verify queries, mappings, or transactions. When testing persistence infrastructure, use an appropriate test database or controlled integration environment.

Do not verify excessive implementation details such as a private helper method being called once if external behavior does not depend on it. Focus on the HTTP contract and meaningful boundary interactions.

## 15. Organizing tests and sample data

To keep tests maintainable, create helpers for repeated test values:

~~~java
final class BookTestData {
    private BookTestData() {}

    static Book book() {
        return Book.create(
                BookId.from(UUID.fromString(
                        "11111111-1111-1111-1111-111111111111")),
                new Isbn("9780132350884"),
                "Core Java");
    }

    static CreateBookForm validForm() {
        CreateBookForm form = new CreateBookForm();
        form.setTitle("Core Java");
        form.setIsbn("9780132350884");
        return form;
    }
}
~~~

This is an illustrative factory; adapt it to the actual constructors or factories of your Domain Model. Sample data should be valid with respect to current invariants. Avoid sharing one oversized fixture across all tests, as changing an unrelated field can break many tests.

Test names should state conditions and outcomes, such as `invalidFormReturnsFormWithoutCallingService` or `detailUsesIdFromPathVariable`. Each test should verify one primary behavior with assertions strong enough to catch real defects.

## 16. Controller test matrix

A Controller test suite for a book management feature might include:

| Request | Expected outcome | Test double |
|---|---|---|
| Valid `GET /books/{id}` | `200`, View `books/detail`, Model has accurate `book` | Stubbed Service and Mapper |
| `GET /books/not-a-uuid` | Binding error / status per contract | Service not called |
| `GET /books/{id}` not found | 404 View or response | Stubbed Service throws error |
| `GET /books/new` | Form View and empty Form DTO | No Service needed, or mocked only for auxiliary data |
| `POST /books` invalid form | Returns form, field errors, Service not called | Mock Service and verify no interactions |
| `POST /books` valid form | Calls Service with accurate command and redirects | Mock Service |
| `POST /books` missing CSRF | Rejected by security filter when CSRF is enabled | Security test setup |
| `POST /books` missing authority | Rejected prior to or at method security | Security test setup |
| API request business error | Expected status and error body | Stubbed Service throws exception |

This matrix is a starting point. Add cases for query parameters, content types, pagination, multipart uploads, or conditional requests when the endpoint actually supports them.

## 17. Common pitfalls

- **Testing Controllers with a real database for every case:** slows tests down and mixes responsibilities across layers.
- **Instantiating Services with `new` inside Controllers:** makes dependencies hard to replace.
- **Calling handlers directly and assuming the endpoint works:** skips routing, binding, validation, and HTTP responses.
- **Mocking the Controller:** the test no longer executes the behavior under test.
- **Mocking everything:** couples tests tightly to internal structure and obscures real behavior.
- **Failing to verify the Service is not called on invalid forms:** invalid requests could accidentally mutate data.
- **Asserting only HTTP status:** misses wrong Views, wrong Model attributes, or wrong redirects.
- **Disabling security filters across all tests:** loses the ability to catch authentication, authorization, and CSRF bugs.
- **Using `standaloneSetup` while forgetting advice/validators/converters:** test behavior diverges from runtime behavior.
- **Using `@SpringBootTest` for simple checks:** increases execution time and makes tests harder to isolate.
- **Verifying too many internal calls:** tests break on refactors even when the HTTP contract is unchanged.

## 18. Conclusion

Testing Controllers with test doubles verifies the HTTP boundary and orchestration responsibilities without booting the entire system. Constructor injection enables passing mocks, stubs, or fakes; MockMvc verifies routing, binding, validation, Models, Views, redirects, and responses; `standaloneSetup` suits minimal configurations, whereas `@WebMvcTest` tests the MVC slice within a Spring context.

When designing tests, identify the HTTP behavior to prove, substitute only dependencies outside the boundary, assert both the response and use case invocations, and keep business unit tests and infrastructure integration tests separate. A clean test suite allows changing Controllers safely without tying tests to databases or unrelated implementation details.
