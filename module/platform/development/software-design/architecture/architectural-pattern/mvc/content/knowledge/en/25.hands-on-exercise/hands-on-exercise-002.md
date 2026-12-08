# Creating Two Views Reflecting the Same Model

## Practice Objectives

In this hands-on exercise, you will build a book catalog management application using Spring MVC and Thymeleaf. The same catalog data source will be presented through two different Views:

- **List View** displays each book along with a form to update the number of available copies.
- **Summary View** displays the total number of titles, total available copies, and a condensed list.

When a book's available copies are updated, both Views must reflect the new value upon reload. This exercise helps you observe how a Model supplies data to multiple Views without duplicating the data source or business rules.

The application uses Java 17+, Spring Boot 3.x, Spring MVC, and Thymeleaf. Data is stored in an in-memory mock repository so you can focus on the MVC flow; once finished, you can replace this repository with a database without rewriting either template.

After completion, you will be able to:

- Distinguish between Domain Model, Spring MVC Model, and View Model.
- Create a shared catalog data source.
- Use a Controller to pass the same View Model to two templates.
- Render the same data in two different presentation formats.
- Update data via POST and redirect following Post/Redirect/Get.
- Write tests verifying that both Views reflect the same updated state.

## 1. Problem Statement

A small library needs a book catalog management page. Staff have two ways to view the data:

1. A list page to view each book and update its available copies.
2. A summary page to view the number of titles and total available copies.

Initial sample data:

| ID | Book Title | Author | Available Copies |
|---:|---|---|---:|
| 1 | Java Fundamentals | Nguyen An | 3 |
| 2 | Web Application Design | Tran Binh | 5 |

Therefore, the total number of titles is 2 and the total available copies is 8.

A staff member updates book ID 1 from 3 copies to 7 copies. After saving:

- The list page must show Java Fundamentals with 7 copies.
- The summary page must show a total of 12 available copies.
- Both pages must fetch data from the same state source.

## 2. Distinguishing Three Model Concepts

In this exercise, the word Model can refer to three related but distinct things:

| Concept | Role in this exercise |
|---|---|
| Domain Model | Book represents a book and its business state |
| Spring MVC Model | Per-request object used to pass attributes from Controller to View |
| View Model | BookCatalogViewModel is data prepared for presentation needs |

Two HTTP requests do not share the same org.springframework.ui.Model instance. Each request has its own Model container. What is shared is the catalog data source and the View Model contract: both Controller methods retrieve state from the same service and place an attribute named catalog into their respective request's Model.

This distinction helps avoid a misconception: you should not store a global mutable Spring Model for multiple users to access simultaneously. Shared state belongs to the repository/service; the Spring Model is merely a presentation data bag for a single request.

## 3. Preparing the Project

Create a Spring Boot project with Java 17 or later and Maven. Add the following dependencies to pom.xml:

    <project xmlns="http://maven.apache.org/POM/4.0.0"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
        <modelVersion>4.0.0</modelVersion>

        <parent>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-parent</artifactId>
            <version>3.4.2</version>
            <relativePath/>
        </parent>

        <groupId>com.example</groupId>
        <artifactId>mvc-two-views</artifactId>
        <version>0.0.1-SNAPSHOT</version>

        <properties>
            <java.version>17</java.version>
        </properties>

        <dependencies>
            <dependency>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-starter-web</artifactId>
            </dependency>

            <dependency>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-starter-thymeleaf</artifactId>
            </dependency>

            <dependency>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-starter-test</artifactId>
                <scope>test</scope>
            </dependency>
        </dependencies>

        <build>
            <plugins>
                <plugin>
                    <groupId>org.springframework.boot</groupId>
                    <artifactId>spring-boot-maven-plugin</artifactId>
                </plugin>
            </plugins>
        </build>
    </project>

Directory structure:

    src/
      main/
        java/com/example/mvctwoviews/
          MvcTwoViewsApplication.java
          model/
            Book.java
          repository/
            InMemoryBookRepository.java
          viewmodel/
            BookItemView.java
            BookCatalogViewModel.java
          service/
            BookCatalogService.java
          web/
            BookController.java
        resources/
          templates/
            books/
              list.html
              summary.html
      test/
        java/com/example/mvctwoviews/
          BookViewsIntegrationTest.java

If using Spring Initializr, select Spring Web, Thymeleaf, and Spring Boot Starter Test. Keep subpackages beneath the package containing the application class so component scanning finds the Controller, Service, and Repository.

## 4. Creating the Application Startup Class

Create MvcTwoViewsApplication.java:

    package com.example.mvctwoviews;

    import org.springframework.boot.SpringApplication;
    import org.springframework.boot.autoconfigure.SpringBootApplication;

    @SpringBootApplication
    public class MvcTwoViewsApplication {

        public static void main(String[] args) {
            SpringApplication.run(MvcTwoViewsApplication.class, args);
        }
    }

@SpringBootApplication enables auto-configuration and component scanning for the application package and its subpackages.

## 5. Creating the Domain Model Book

Create model/Book.java:

    package com.example.mvctwoviews.model;

    public record Book(
            long id,
            String title,
            String author,
            int availableCopies) {

        public Book {
            if (availableCopies < 0) {
                throw new IllegalArgumentException(
                        "Available copies must not be negative");
            }
        }
    }

Book represents the business data of a book. Using a record creates an immutable object: when the number of copies changes, the repository stores a new Book instead of mutating the existing object directly.

The non-negative copy count rule is protected right in the constructor. Thus, anywhere a Book is constructed must satisfy this invariant, not just the UI form.

## 6. Creating the Shared Repository

Create repository/InMemoryBookRepository.java:

    package com.example.mvctwoviews.repository;

    import com.example.mvctwoviews.model.Book;
    import org.springframework.stereotype.Repository;

    import java.util.Comparator;
    import java.util.List;
    import java.util.Map;
    import java.util.Optional;
    import java.util.concurrent.ConcurrentHashMap;

    @Repository
    public class InMemoryBookRepository {

        private final Map<Long, Book> books =
                new ConcurrentHashMap<>();

        public InMemoryBookRepository() {
            books.put(1L, new Book(
                    1L, "Java Fundamentals", "Nguyen An", 3));

            books.put(2L, new Book(
                    2L, "Web Application Design", "Tran Binh", 5));
        }

        public List<Book> findAll() {
            return books.values()
                    .stream()
                    .sorted(Comparator.comparingLong(Book::id))
                    .toList();
        }

        public Optional<Book> updateAvailableCopies(
                long id,
                int availableCopies) {

            Book updated = books.computeIfPresent(
                    id,
                    (key, current) -> new Book(
                            current.id(),
                            current.title(),
                            current.author(),
                            availableCopies));

            return Optional.ofNullable(updated);
        }
    }

The Repository is a Spring singleton bean, so requests within the same application instance access the same books map. ConcurrentHashMap supports safer updates when concurrent requests occur; computeIfPresent replaces the value for an ID as an atomic operation on that key.

This is only an illustrative repository. In-memory data is lost when the application restarts and is not shared across independently running instances. In real deployments, replace it with a database or shared data store.

## 7. Creating the View Model Used by Both Views

Create viewmodel/BookItemView.java:

    package com.example.mvctwoviews.viewmodel;

    public record BookItemView(
            long id,
            String title,
            String author,
            int availableCopies) {
    }

Create viewmodel/BookCatalogViewModel.java:

    package com.example.mvctwoviews.viewmodel;

    import java.util.List;

    public record BookCatalogViewModel(
            List<BookItemView> books,
            int totalBooks,
            int totalAvailableCopies) {

        public BookCatalogViewModel {
            books = List.copyOf(books);
        }
    }

BookItemView contains only the fields needed for display. BookCatalogViewModel bundles the list and aggregate metrics so the View does not have to perform calculations itself.

Both the list page and the summary page will use the same BookCatalogViewModel type, the same catalog attribute name, and the same fields. As a result, both templates can choose different presentation layouts without accessing the repository directly.

## 8. Creating the Service Providing the Model for Views

Create service/BookCatalogService.java:

    package com.example.mvctwoviews.service;

    import com.example.mvctwoviews.model.Book;
    import com.example.mvctwoviews.repository.InMemoryBookRepository;
    import com.example.mvctwoviews.viewmodel.BookCatalogViewModel;
    import com.example.mvctwoviews.viewmodel.BookItemView;
    import org.springframework.stereotype.Service;

    import java.util.List;

    @Service
    public class BookCatalogService {

        private final InMemoryBookRepository repository;

        public BookCatalogService(
                InMemoryBookRepository repository) {
            this.repository = repository;
        }

        public BookCatalogViewModel getCatalog() {
            List<BookItemView> items = repository.findAll()
                    .stream()
                    .map(this::toItemView)
                    .toList();

            int totalAvailableCopies = items.stream()
                    .mapToInt(BookItemView::availableCopies)
                    .sum();

            return new BookCatalogViewModel(
                    items,
                    items.size(),
                    totalAvailableCopies);
        }

        public boolean updateAvailableCopies(
                long bookId,
                int availableCopies) {

            if (availableCopies < 0) {
                throw new IllegalArgumentException(
                        "Available copies must not be negative");
            }

            return repository.updateAvailableCopies(
                    bookId,
                    availableCopies).isPresent();
        }

        private BookItemView toItemView(Book book) {
            return new BookItemView(
                    book.id(),
                    book.title(),
                    book.author(),
                    book.availableCopies());
        }
    }

getCatalog() always reads the current state from the repository and builds a new View Model. Two requests calling this method receive two separate View Model objects, yet they are built from the same data source.

updateAvailableCopies() modifies the data source. The next request calling getCatalog() will receive the updated state. The Service coordinates the update operation; the Controller does not need to know how the map is stored.

## 9. Creating the Controller with Two View Endpoints

Create web/BookController.java:

    package com.example.mvctwoviews.web;

    import com.example.mvctwoviews.service.BookCatalogService;
    import org.springframework.http.HttpStatus;
    import org.springframework.stereotype.Controller;
    import org.springframework.ui.Model;
    import org.springframework.web.bind.annotation.GetMapping;
    import org.springframework.web.bind.annotation.PathVariable;
    import org.springframework.web.bind.annotation.PostMapping;
    import org.springframework.web.bind.annotation.RequestMapping;
    import org.springframework.web.bind.annotation.RequestParam;
    import org.springframework.web.servlet.mvc.support.RedirectAttributes;
    import org.springframework.web.server.ResponseStatusException;

    @Controller
    @RequestMapping("/books")
    public class BookController {

        private final BookCatalogService catalogService;

        public BookController(BookCatalogService catalogService) {
            this.catalogService = catalogService;
        }

        @GetMapping
        public String list(Model model) {
            model.addAttribute(
                    "catalog",
                    catalogService.getCatalog());

            return "books/list";
        }

        @GetMapping("/summary")
        public String summary(Model model) {
            model.addAttribute(
                    "catalog",
                    catalogService.getCatalog());

            return "books/summary";
        }

        @PostMapping("/{id}/copies")
        public String updateCopies(
                @PathVariable long id,
                @RequestParam int availableCopies,
                RedirectAttributes redirectAttributes) {

            if (availableCopies < 0) {
                redirectAttributes.addFlashAttribute(
                        "errorMessage",
                        "Available copies must be greater than or equal to 0.");

                return "redirect:/books";
            }

            boolean updated = catalogService.updateAvailableCopies(
                    id,
                    availableCopies);

            if (!updated) {
                throw new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Book not found");
            }

            redirectAttributes.addFlashAttribute(
                    "successMessage",
                    "Available copies updated.");

            return "redirect:/books";
        }
    }

The two GET methods differ in the View they return, but both call catalogService.getCatalog() and both add the catalog attribute to the Spring Model. Both templates will receive the same data structure.

POST updates the data and then redirects to /books. This is the Post/Redirect/Get pattern: after a successful POST, the browser receives a redirect and reloads the page with GET. Refreshing the page will not accidentally resubmit the previous POST.

If the ID does not exist, the Controller returns 404. Negative values are rejected and display a message. Values that cannot be converted to an integer will encounter a Spring MVC binding/conversion error.

## 10. Creating the First View: List Page

Create resources/templates/books/list.html:

    <!DOCTYPE html>
    <html lang="en" xmlns:th="http://www.thymeleaf.org">
    <head>
        <meta charset="UTF-8">
        <title>Book List</title>
    </head>
    <body>
        <header>
            <h1>Book List</h1>
            <nav>
                <a th:href="@{/books/summary}">View summary</a>
            </nav>
        </header>

        <p>
            Total book titles:
            <strong th:text="${catalog.totalBooks}">0</strong>
        </p>

        <p>
            Total available copies:
            <strong th:text="${catalog.totalAvailableCopies}">0</strong>
        </p>

        <p th:if="${successMessage}"
           role="status"
           th:text="${successMessage}"></p>

        <p th:if="${errorMessage}"
           role="alert"
           th:text="${errorMessage}"></p>

        <table>
            <thead>
                <tr>
                    <th>ID</th>
                    <th>Book Title</th>
                    <th>Author</th>
                    <th>Available Copies</th>
                    <th>Update</th>
                </tr>
            </thead>
            <tbody>
                <tr th:each="book : ${catalog.books}">
                    <td th:text="${book.id}">1</td>
                    <td th:text="${book.title}">Java Fundamentals</td>
                    <td th:text="${book.author}">Nguyen An</td>
                    <td th:text="${book.availableCopies}">3</td>
                    <td>
                        <form
                            th:action="@{/books/{id}/copies(id=${book.id})}"
                            method="post">
                            <label>
                                New copies
                                <input
                                    type="number"
                                    name="availableCopies"
                                    min="0"
                                    required
                                    th:value="${book.availableCopies}">
                            </label>
                            <button type="submit">Save</button>
                        </form>
                    </td>
                </tr>
            </tbody>
        </table>
    </body>
    </html>

This page uses catalog.books to iterate through the list. Each row displays book information and includes a form that submits the new copy count to the POST endpoint.

Aggregate metrics are also read from catalog; the template only displays data, without querying the repository or summing from the database itself.

## 11. Creating the Second View: Summary Page

Create resources/templates/books/summary.html:

    <!DOCTYPE html>
    <html lang="en" xmlns:th="http://www.thymeleaf.org">
    <head>
        <meta charset="UTF-8">
        <title>Catalog Summary</title>
    </head>
    <body>
        <header>
            <h1>Book Catalog Summary</h1>
            <nav>
                <a th:href="@{/books}">Back to list</a>
            </nav>
        </header>

        <section>
            <h2>Catalog Metrics</h2>

            <p>
                Number of titles:
                <strong th:text="${catalog.totalBooks}">0</strong>
            </p>

            <p>
                Total available copies:
                <strong th:text="${catalog.totalAvailableCopies}">0</strong>
            </p>
        </section>

        <section>
            <h2>Books in Catalog</h2>
            <ul>
                <li th:each="book : ${catalog.books}">
                    <strong th:text="${book.title}">Java Fundamentals</strong>
                    <span> — </span>
                    <span th:text="${book.availableCopies}">3</span>
                    <span> available copies</span>
                </li>
            </ul>
        </section>
    </body>
    </html>

The summary page uses the same catalog but presents the data as metrics and a condensed list. The template does not need to know whether data is stored in a ConcurrentHashMap, a database, or an external service.

## 12. Running the Application and Verifying in the Browser

From the project directory, run:

    mvnw.cmd spring-boot:run

If Maven is installed, you can use:

    mvn spring-boot:run

Open the two URLs:

- http://localhost:8080/books — the list page.
- http://localhost:8080/books/summary — the summary page.

### Expected Initial Results

| Metric | Value |
|---|---:|
| Number of titles | 2 |
| Total available copies | 8 |

| Book | Copies |
|---|---:|
| Java Fundamentals | 3 |
| Web Application Design | 5 |

Try updating Java Fundamentals from 3 to 7 on the list page. After clicking Save, the application redirects to /books. Open the summary page or reload it.

### Results After Update

| Metric | Value |
|---|---:|
| Number of titles | 2 |
| Total available copies | 12 |

| Book | Copies |
|---|---:|
| Java Fundamentals | 7 |
| Web Application Design | 5 |

If the list page shows 7 while the summary page still shows 8, check whether both Controller methods call the same BookCatalogService and whether the service reads from the same repository bean.

## 13. Testing That Both Views Reflect the Same Data

Create src/test/java/com/example/mvctwoviews/BookViewsIntegrationTest.java:

    package com.example.mvctwoviews;

    import com.example.mvctwoviews.repository.InMemoryBookRepository;
    import com.example.mvctwoviews.viewmodel.BookCatalogViewModel;
    import org.junit.jupiter.api.BeforeEach;
    import org.junit.jupiter.api.Test;
    import org.springframework.beans.factory.annotation.Autowired;
    import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
    import org.springframework.boot.test.context.SpringBootTest;
    import org.springframework.test.web.servlet.MockMvc;
    import org.springframework.test.web.servlet.MvcResult;

    import static org.junit.jupiter.api.Assertions.assertEquals;
    import static org.hamcrest.Matchers.containsString;
    import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
    import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
    import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
    import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.model;
    import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
    import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
    import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.view;

    @SpringBootTest
    @AutoConfigureMockMvc
    class BookViewsIntegrationTest {

        @Autowired
        MockMvc mockMvc;

        @Autowired
        InMemoryBookRepository repository;

        @BeforeEach
        void resetData() {
            repository.updateAvailableCopies(1L, 3);
            repository.updateAvailableCopies(2L, 5);
        }

        @Test
        void bothViewsReflectTheSameUpdatedCatalog() throws Exception {

            MvcResult listBefore = mockMvc.perform(get("/books"))
                    .andExpect(status().isOk())
                    .andExpect(view().name("books/list"))
                    .andExpect(model().attributeExists("catalog"))
                    .andReturn();

            MvcResult summaryBefore =
                    mockMvc.perform(get("/books/summary"))
                            .andExpect(status().isOk())
                            .andExpect(view().name("books/summary"))
                            .andExpect(model().attributeExists("catalog"))
                            .andReturn();

            BookCatalogViewModel listCatalog =
                    (BookCatalogViewModel) listBefore
                            .getModelAndView()
                            .getModel()
                            .get("catalog");

            BookCatalogViewModel summaryCatalog =
                    (BookCatalogViewModel) summaryBefore
                            .getModelAndView()
                            .getModel()
                            .get("catalog");

            assertEquals(listCatalog, summaryCatalog);
            assertEquals(8, listCatalog.totalAvailableCopies());

            mockMvc.perform(post("/books/1/copies")
                            .param("availableCopies", "7"))
                    .andExpect(status().is3xxRedirection())
                    .andExpect(redirectedUrl("/books"));

            mockMvc.perform(get("/books"))
                    .andExpect(status().isOk())
                    .andExpect(content().string(containsString("7")));

            mockMvc.perform(get("/books/summary"))
                    .andExpect(status().isOk())
                    .andExpect(content().string(containsString("12")));
        }
    }

This test verifies:

1. GET /books selects the books/list View and provides the catalog attribute.
2. GET /books/summary selects the books/summary View and also provides catalog.
3. Both View Models have equal initial values.
4. POST updates the book copy count successfully and redirects.
5. The list HTML reflects the new copy count of 7.
6. The summary HTML reflects the new total of 12.

assertEquals compares the values of the two View Model records rather than requiring the two requests to share the same Spring Model object. This is the desired behavior: each request has its own container while reading the same business state.

Run the tests:

    mvnw.cmd test

If using an installed Maven:

    mvn test

## 14. Testing Edge Cases

Once the main flow works, add tests for the following cases:

| Scenario | Expected Outcome |
|---|---|
| Update copies to 0 | Accepted; both Views show 0 and the updated total |
| Update with negative copies | Redirects to the list with an error message; data unchanged |
| Non-existent book ID | Returns 404 |
| Non-integer value | Spring MVC returns an appropriate binding/conversion error |
| Reload summary page after update | Displays updated data from the repository |
| Open list and summary in two tabs | Each new request reads the current state |

In the example, the HTML form has min="0" to assist users, but validation in the Controller and the invariant in Book provide server-side protection. Clients can bypass HTML attributes and send requests directly.

Spring Security is not currently enabled in this application. If you add session authentication, enable CSRF protection and ensure POST forms include a CSRF token as configured by Spring Security. Do not disable CSRF just to make forms work.

## 15. Extension Exercises

### Extension 1: Add a Third View

Create a /books/available page that lists only books with at least one available copy. The new View must still retrieve data from BookCatalogService without creating a separate repository or list.

### Extension 2: Add Search

Add a query parameter q to the list page. Search results must be produced from the same data source. Clearly distinguish between total books in the entire catalog and the count of filtered results as two separate metrics.

### Extension 3: Add Validation with Bean Validation

Create a request/form DTO with @Min(0) and use @Valid along with BindingResult. When validation fails, re-render the form with appropriate errors. Ensure the repository is not updated when data is invalid.

### Extension 4: Replace the Repository with a Database

Replace InMemoryBookRepository with a Spring Data JPA repository. Keep BookCatalogService, BookCatalogViewModel, and both templates unchanged if the data contract remains the same. This tests the degree of separation between persistence and presentation.

### Extension 5: Use a Shared Fragment

Create a Thymeleaf fragment for the navigation bar or the catalog metrics section. Both Views can include the fragment while keeping their own layouts. Do not move data queries into the fragment.

## 16. Self-Assessment Questions

1. Where in the Controller do the two GET endpoints use the same data yet return two different View names?
2. Why should a single global Spring Model object not be stored for two requests?
3. How does BookCatalogViewModel differ from Book?
4. If both templates queried the repository themselves, what design problems could arise?
5. Why should a successful update POST redirect instead of directly rendering the list page?
6. If the repository is replaced by a database, which components can remain unchanged?
7. How can you verify that both Views genuinely reflect the same state after an update?
8. If the application runs multiple instances, does the current in-memory repository still guarantee that two instances see the same data? Why or why not?

## 17. Completion Criteria

The hands-on exercise is considered complete when:

- The application starts up cleanly.
- /books renders the list View correctly.
- /books/summary renders the summary View correctly.
- Both endpoints use the same BookCatalogService.
- Both place the catalog attribute into the Spring Model.
- Both templates use the same BookCatalogViewModel contract.
- Updating copy counts via POST modifies the shared data source.
- After redirecting and reloading, both Views display the new values.
- Negative values are rejected and non-existent IDs are handled appropriately.
- Integration tests confirm that both Views reflect the same data.

## Conclusion

Two Views can present the same Model in different ways without duplicating data or access logic. In this exercise, BookCatalogService reads a single catalog source and creates a BookCatalogViewModel; the Controller places the catalog attribute into the request Model and selects either the list or summary template. When a POST action updates the repository, subsequent requests for both Views read the new state.

The key takeaway is distinguishing the business state source from the Spring MVC Model used to pass data for a single request. Each request has its own Model container, yet Views can still reflect a single data source and a single View Model contract. This organization keeps Controllers thin, Views focused on presentation, and data consistent across multiple perspectives.
