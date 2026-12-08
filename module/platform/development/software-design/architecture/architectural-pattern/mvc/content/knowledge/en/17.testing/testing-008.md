# End-to-End User Flow Testing

An MVC feature is only truly complete when users can complete its full journey: opening a screen, entering data, submitting a form, receiving feedback, viewing results, and continuing their workflow. A Service unit test can prove business rules work, yet cannot confirm URLs are mapped properly, forms bind every field, CSRF is handled, redirects land on the right page, or data is actually persisted.

**End-to-end user flow testing** verifies a meaningful journey from the user's starting point to the final observable outcome. In a Model–View–Controller (MVC) application, that journey typically traverses the View, Controller, Application Service, Model, Repository, database, and back to an HTML or JSON response.

This lesson uses a task management application as an example: a user logs in, creates a task, views details, completes the task, and verifies the updated status. We will distinguish test levels, build an integrated MVC test using Spring MockMvc, and verify real browser interactions using Playwright.

## 1. What does an end-to-end user flow include?

Consider the journey of creating and completing a task:

1. The user opens the task list page.
2. Selects **Create task** to open the form.
3. Enters a title and description, then submits the form.
4. The server validates inputs, creates the task, and redirects to the detail page.
5. The user views the persisted details.
6. Selects **Complete**.
7. The server checks permissions and state, updates the Model, and persists changes.
8. The detail page displays the completed status.

This flow crosses multiple boundaries:

| Boundary | What to verify |
|---|---|
| Browser → View | Visible controls, labels, and actionable state |
| View → Controller | URLs, HTTP methods, and form payloads match contract |
| Controller → Service | Parameters, user identity, and actions pass accurately |
| Service → Model | Business rules and state transitions apply |
| Model/Repository → Database | Data is persisted durably and consistently |
| Controller → Response | Status, redirect, headers, View, or JSON match contract |
| Response → Browser | User sees the outcome and can continue the journey |

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser / View
    participant C as MVC Controller
    participant S as Application Service
    participant M as Domain Model
    participant R as Repository
    participant DB as Database

    U->>B: Open create task form
    B->>C: GET /tasks/new
    C-->>B: 200 HTML form
    U->>B: Enter data and submit
    B->>C: POST /tasks + form data
    C->>S: create(command, actor)
    S->>M: Create Task
    S->>R: save(task)
    R->>DB: INSERT task
    DB-->>R: New ID
    R-->>S: Saved Task
    S-->>C: Creation result
    C-->>B: Redirect to /tasks/{id}
    B->>C: GET /tasks/{id}
    C-->>B: 200 HTML detail
    U->>B: Select Complete
    B->>C: POST /tasks/{id}/complete
    C->>S: complete(id, actor)
    S->>M: Check and transition state
    S->>R: Persist update
    R->>DB: UPDATE task
    DB-->>R: Commit
    S-->>C: Completion result
    C-->>B: Redirect or updated response
    B->>C: GET /tasks/{id}
    C-->>B: Updated detail page
```

An end-to-end test does not need to assert every line of code at every layer. It must prove that critical journeys work across real boundaries and produce the right final state.

## 2. Distinguishing unit tests, integration tests, and end-to-end tests

Do not rely on a single test type for everything. Each level carries different costs and fault-detection strengths.

| Test level | Scope | Common Java/Spring tools | Bugs detected |
|---|---|---|---|
| Unit test | A single class or small behavior | JUnit, Mockito, AssertJ | Business rules, conditional branches, state transitions |
| MVC slice test | Controller and required Spring MVC infrastructure | `@WebMvcTest`, MockMvc | Routes, binding, validation, status, Views, JSON |
| Integration test | Multiple layers running with real/simulated dependencies and DB | `@SpringBootTest`, Testcontainers, MockMvc | Mappings, transactions, repositories, migrations, security |
| Browser E2E test | Running application operated through a browser | Playwright, Selenium | JavaScript, navigation, forms, focus, rendering, and user journeys |

### Unit tests remain essential

A unit test for `Task.complete()` verifies that an in-progress task transitions to completed and a cancelled task is rejected. These run fast and cover edge cases effortlessly.

### MVC slice tests verify the web boundary

`@WebMvcTest` loads only the needed MVC slice and usually mocks Services. It works well for confirming Controllers accept requests, bind data, and produce expected responses. Because Services and repositories are typically mocked, it does not prove data is saved to a real database.

### Integration tests verify multi-layer collaboration

`@SpringBootTest` combined with MockMvc boots the full Spring application, dispatches through `DispatcherServlet`, and runs real Services and Repositories. Paired with a production-compatible test database, it confirms data commits and reloads accurately.

### Browser E2E tests confirm the real experience

MockMvc does not execute a browser, CSS, or JavaScript. Browser E2E tests open the application in a real browser, interact via accessible labels and roles, and observe rendered pages after each step. This is closest to real user behavior, though slower and more sensitive to environmental factors.

A balanced suite contains many unit tests, targeted MVC/integration tests for key boundaries, and a small set of E2E tests for high-value journeys.

## 3. Choosing high-value journeys to test

You do not need an E2E test for every input permutation. Start from product-critical journeys and their risks.

Example for a task management app:

| Journey | Why it matters | Outcomes to verify |
|---|---|---|
| Create a valid task | Core data creation flow | Task is saved and detail page displays properly |
| Submit form without title | Verifies validation UX | Title field error appears; invalid data is not saved |
| Complete a task | Verifies state transition | Final status is `COMPLETED` |
| Unauthorized user attempts task edit | Verifies access control | Request rejected; data unchanged |
| Task not found | Verifies missing-resource handling | Page or API returns `404` per contract |
| Concurrent edits by two users | Verifies conflict handling | Newer data is not overwritten by stale submission |

Prioritize flows that create or mutate data, authentication/authorization, payments or irreversible actions, and multi-layer workflows. Small calculations and input variations belong in unit tests rather than being repeated in a browser.

## 4. Writing scenarios from the user's perspective

A good scenario states initial conditions, actions, and observable outcomes. You can use **Given – When – Then**:

```text
Given: User Alice is logged in and permitted to create tasks in the project.
When: Alice opens the form, enters the title "Prepare report", and submits.
Then: The task is created, the browser navigates to the detail page, and the title is displayed.

When: Alice selects "Complete".
Then: The task status is saved as COMPLETED and the page displays the completed status.
```

Scenarios must specify verifiable outcomes. Checking only that a button was clicked is insufficient; verify the resulting state or response.

Scenarios should not couple to implementation details such as internal method names, repository call order, or non-semantic DOM structure. Those details belong in unit tests or specialized integration tests.

## 5. Testing MVC flows with Spring MockMvc and a real database

MockMvc runs requests through Spring MVC infrastructure inside the test process. Combined with `@SpringBootTest`, real Controllers, Services, Repositories, and MVC configuration run as in production without opening an HTTP port.

The example below assumes the application provides:

- `POST /tasks` accepts form fields `title` and `description`, then redirects to `/tasks/{id}` upon creation.
- `GET /tasks/{id}` renders the `tasks/detail` template.
- `POST /tasks/{id}/complete` completes the task and redirects.
- Spring Security enforces authentication and CSRF on state-changing requests.
- `TaskRepository` can query back saved data.

```java
@SpringBootTest
@AutoConfigureMockMvc
class TaskJourneyMvcIT {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    TaskRepository taskRepository;

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void userCreatesViewsAndCompletesTask() throws Exception {
        String title = "task-" + UUID.randomUUID();

        MvcResult createResult = mockMvc.perform(post("/tasks")
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                        .param("title", title)
                        .param("description", "Documentation to prepare"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        String redirectedUrl = createResult.getResponse().getRedirectedUrl();
        assertThat(redirectedUrl).isNotNull();
        String detailPath = URI.create(redirectedUrl).getPath();
        long taskId = Long.parseLong(
                detailPath.substring(detailPath.lastIndexOf('/') + 1));

        mockMvc.perform(get(detailPath))
                .andExpect(status().isOk())
                .andExpect(view().name("tasks/detail"))
                .andExpect(content().string(containsString(title)));

        mockMvc.perform(post("/tasks/{id}/complete", taskId)
                        .with(csrf()))
                .andExpect(status().is3xxRedirection());

        Task saved = taskRepository.findById(taskId).orElseThrow();
        assertThat(saved.getStatus()).isEqualTo(TaskStatus.COMPLETED);

        mockMvc.perform(get(detailPath))
                .andExpect(status().isOk())
                .andExpect(view().name("tasks/detail"));
    }
}
```

This is a structural template; route names, form fields, templates, and enums must match your application. The test uses `@WithMockUser` to supply a Spring Security identity and `.with(csrf())` for POST requests. If the Controller expects a custom principal such as `AppUserPrincipal`, use `@WithUserDetails`, a custom `WithSecurityContext`, or a request post-processor supplying that principal type.

`status().is3xxRedirection()` fits when the contract requires any redirect. If the application specifies `303 See Other`, assert that exact status. Redirecting after POST follows Post/Redirect/Get so refreshing the result page does not re-submit the form.

The test omits `@Transactional` at the method level. This lets requests traverse Service transactions and commit like normal requests, allowing the repository to reload persisted data afterward. To maintain test isolation, use a dedicated test database, unique identifiers, and explicit cleanup—never share a production database.

## 6. Testing form validation branches

End-to-end flows must also cover invalid user inputs. For HTML forms, validation typically returns the template with field errors instead of persisting records.

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void invalidTitleReturnsFormWithFieldError() throws Exception {
    mockMvc.perform(post("/tasks")
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                    .param("title", " ")
                    .param("description", "Description"))
            .andExpect(status().isOk())
            .andExpect(view().name("tasks/form"))
            .andExpect(model().attributeHasFieldErrors("form", "title"));
}
```

This test verifies the Controller–View boundary: the request binds, validation runs, and errors enter the model. To prove invalid data was not saved, query the repository using a test-specific identifier or use a clean test database per test. Avoid asserting total table row counts if tests may execute in parallel.

For JSON APIs, assert status codes and error schemas instead of template names:

```java
mockMvc.perform(post("/api/tasks")
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {"title":" ","description":"Description"}
            """))
    .andExpect(status().isBadRequest())
    .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
    .andExpect(jsonPath("$.errors[0].field").value("title"));
```

## 7. Verifying durable data, not just responses

An endpoint can return a redirect or `200 OK` without saving data accurately. For state-mutating journeys, verify at least one persistence outcome or re-query through a read endpoint.

Three common verification methods:

1. **Query via repository:** suits integration tests verifying database state.
2. **Send a follow-up GET:** confirms what the application presents to users after the action.
3. **Verify controlled side effects:** confirm outbox events, simulated emails, or emitted messages match contract.

Do not rely solely on verifying a mock Service was called. An MVC slice test confirms the Controller called the Service, but verifying real storage requires an integration test hitting a real repository and database.

For data that must persist across multiple requests, let requests run through normal transactions and read back afterward. Wrapping the test in an outer transaction can cause requests to join the test transaction, blurring commit boundaries. Choose transaction management intentionally and understand how your framework scopes transactions per test type.

## 8. Testing flows through a real browser

MockMvc does not execute JavaScript or browser layout. To confirm users can complete actions end-to-end, use browser automation tools such as Playwright or Selenium.

Playwright Java example illustrating a task creation journey:

```java
class TaskJourneyE2ETest {

    @Test
    void userCreatesTaskThroughBrowser() {
        try (Playwright playwright = Playwright.create()) {
            Browser browser = playwright.chromium().launch(
                    new BrowserType.LaunchOptions().setHeadless(true));
            BrowserContext context = browser.newContext();
            Page page = context.newPage();

            String baseUrl = System.getProperty(
                    "app.baseUrl", "http://localhost:8080");
            String title = "task-" + UUID.randomUUID();

            page.navigate(baseUrl + "/login");
            page.getByLabel("Username").fill("e2e-user");
            page.getByLabel("Password").fill(
                    System.getenv("E2E_USER_PASSWORD"));
            page.getByRole(AriaRole.BUTTON,
                    new Page.GetByRoleOptions().setName("Sign in")).click();

            page.waitForURL("**/tasks");
            page.getByRole(AriaRole.LINK,
                    new Page.GetByRoleOptions().setName("Create task")).click();
            page.getByLabel("Title").fill(title);
            page.getByLabel("Description").fill("Created via real browser");
            page.getByRole(AriaRole.BUTTON,
                    new Page.GetByRoleOptions().setName("Save")).click();

            page.waitForURL("**/tasks/*");
            PlaywrightAssertions.assertThat(
                    page.getByRole(AriaRole.HEADING,
                            new Page.GetByRoleOptions().setName(title)))
                    .isVisible();

            browser.close();
        }
    }
}
```

The example assumes the app is running under a test profile, successful login redirects to `/tasks`, the `e2e-user` account exists in the test database, and `E2E_USER_PASSWORD` is securely supplied via environment variables. Labels, routes, and headings must match the real UI. Playwright imports and dependencies must be added to the test module.

Playwright locates controls by role and label, which is more resilient than selectors tied to DOM hierarchy or internal CSS classes and encourages accessible UI naming. `waitForURL` and visibility assertions wait on actual conditions; avoid `Thread.sleep()` to guess when pages finish loading.

### When are browser tests needed?

Browser E2E tests are especially valuable when journeys depend on:

- JavaScript validation or asynchronous UI updates.
- Menus, modals, tabs, drag-and-drop, or multi-step interactions.
- Real browser navigation, cookies, sessions, and redirects.
- Focus management, keyboard usage, live alerts, and accessibility.
- HTML/CSS rendering on target browsers.

Do not push every validation check or boundary input into browser tests. Keep E2E focused on a small set of critical journeys while checking detailed validation and logic faster in MVC/integration/unit tests.

## 9. Testing security within user journeys

A happy path for an authorized user does not prove the application is secure. Test branches involving identity and permissions.

Examples:

- Unauthenticated users visiting protected pages must be prompted to authenticate.
- Regular users cannot access admin-only actions.
- User A cannot modify a private task belonging to User B simply by changing the URL ID.
- POST requests missing a CSRF token are rejected when using cookie sessions with CSRF protection.
- Responses never leak data from resources the user is unauthorized to view.

MockMvc can test the security filter chain using Spring Security Test:

```java
@Test
@WithMockUser(username = "bob", roles = "USER")
void userCannotCompleteAnotherUsersTask() throws Exception {
    mockMvc.perform(post("/tasks/{id}/complete", taskOwnedByAlice)
                    .with(csrf()))
            .andExpect(status().isForbidden());

    Task unchanged = taskRepository.findById(taskOwnedByAlice).orElseThrow();
    assertThat(unchanged.getStatus()).isEqualTo(TaskStatus.IN_PROGRESS);
}
```

This test assumes `taskOwnedByAlice` was created by a fixture and application policy returns `403`. Some applications return `404` to hide resource existence; tests must match the published policy. If an endpoint requires a specific role, test both valid and invalid roles.

Never rely solely on hiding buttons in the View. Authorization must be enforced server-side on every request and per specific resource.

## 10. Testing errors and flow resilience

User journeys must degrade gracefully when errors occur:

| Scenario | Expected behavior |
|---|---|
| Validation failure | Retains inputs, highlights invalid fields, creates no records |
| Session expired on submit | Redirects to login or returns `401` per contract |
| Resource deleted by someone else | Displays not-found message or appropriate guidance |
| Concurrent state update | Reports conflict, offers data reload |
| Transient downstream failure | Displays understandable error without faking success |
| Repeated clicks/submissions | Clear UI feedback; server avoids duplicate effects when idempotency applies |

Tests should verify both the response and post-error data. For instance, attempting to complete a cancelled task may return `409 Conflict`, yet more importantly the stored status stays `CANCELLED` with no completion side effects emitted.

For asynchronous tasks, wait for completion via bounded polling or test-hook events rather than long fixed sleeps. For emails or webhooks, use SMTP sinks, WireMock, or fake adapters to inspect delivery counts and payloads without hitting production services.

## 11. Preparing reliable test data

An E2E test often needs initial users, projects, permissions, and resources. If data depends on prior tests, execution order, or shared databases, results become flaky.

Useful principles:

- Build fixtures via explicit factories or setup APIs.
- For browser E2E, seed users and prerequisite data via fixtures or dedicated test APIs; perform only the target journey actions through the UI.
- Use unique IDs and names, such as UUIDs, to avoid cross-run collisions.
- Seed needed data before each test or isolate databases per suite.
- Clean up after tests via transactions, controlled truncation, or disposable databases.
- Run real migrations so test schemas match production.
- Avoid depending on random sample data or personal local environments.
- Never use real production accounts, tokens, or customer data in tests.

With Spring Boot, Testcontainers can launch PostgreSQL or your target DBMS during test runs. Matching the production database engine uncovers SQL, type, collation, and transaction differences that H2 may hide.

General example:

```java
@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class TaskJourneyDatabaseIT {

    @Container
    static PostgreSQLContainer<?> database =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configureDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", database::getJdbcUrl);
        registry.add("spring.datasource.username", database::getUsername);
        registry.add("spring.datasource.password", database::getPassword);
    }
}
```

This snippet illustrates container configuration; Testcontainers dependencies, JDBC drivers, and migration strategies must be configured in the project. Pin container image versions per team update policy—never use `latest` for reproducible tests.

## 12. Test isolation and avoiding order dependencies

E2E tests may run concurrently in CI. If two tests edit the same account or use the same hardcoded task title, they can collide.

Ensure:

- Each test owns its own data or namespace.
- Tests never depend on previous tests having logged in or created records.
- A fresh browser context/session is created for every test.
- Database cleanup does not wipe records used by parallel tests.
- Tests do not share ports, files, or queues without isolation.
- Failed tests capture logs, screenshots, and traces for diagnosis.

Avoid adding `@DirtiesContext` after every test to solve data leaks. Rebuilding the Spring context repeatedly is slow and masks fixture design flaws. Use it only when a test irreversibly mutates context state.

## 13. Keeping browser tests stable

E2E tests turn flaky when built on fragile timings or brittle selectors.

**Wait on conditions, not time.** Use `waitForURL`, visibility assertions, network responses, or UI state transitions instead of fixed sleeps.

**Use meaningful selectors.** Prefer roles, labels, and accessible names. When `data-testid` is needed for elements lacking semantic identifiers, keep names stable.

**Avoid unnecessary display-order assumptions.** Locate records by unique titles instead of always picking the first row.

**Control data and time.** Use deterministic fixtures, controllable clocks in integration tests for time-sensitive logic, and avoid relying on the CI runner's time zone.

**Capture failure artifacts.** Collect screenshots, traces, console logs, and failed requests to distinguish application bugs, test bugs, and environment failures.

**Keep tests short and focused.** A 30-step test is hard to debug when it breaks. Split journeys into independent scenarios starting from clean fixtures.

## 14. Checking accessibility within journeys

User journeys are not mouse-only. Incorporate essential checks into E2E runs:

- Forms can be navigated via keyboard and submitted with Enter.
- Every input has an associated label.
- Buttons have accessible names describing their actions.
- Validation errors are linked to corresponding fields.
- Opening a dialog moves focus inside it, and closing returns focus to the trigger.
- Dynamic success or error alerts are announced to assistive technologies.
- Focus is not lost during partial View updates.

Browser tests do not replace specialized accessibility audits, yet they safeguard essential behaviors on critical journeys.

## 15. Performance checks on a journey

A flow can be functionally accurate yet too slow for users to finish. Once journeys are stable, measure key checkpoints:

- Time to load forms and list pages.
- Response time after form submission.
- Detail page load time after redirect.
- SQL query count per request.
- p50/p95/p99 latency under representative load.
- Wait time across external dependencies.

Do not use standalone browser E2E tests as load benchmarks. Load testing needs dedicated tools, representative datasets, and controlled environments. E2E can, however, enforce latency budgets on key actions and catch major regressions.

## 16. Organizing the test suite in an MVC project

Reference layout:

```text
src/test/java/com/example/
  domain/
    TaskTest.java
  application/
    TaskServiceTest.java
  web/
    TaskControllerWebTest.java
  integration/
    TaskJourneyMvcIT.java
    TaskRepositoryIT.java
  support/
    TaskTestDataFactory.java
    SecurityTestSupport.java

e2e/
  task-journey.spec.ts
```

Directory names are suggestions; JUnit and Playwright Java can live in the same project or browser suites can sit in a separate directory. What matters is distinguishing clearly which tests mock Services, which hit real databases, and which drive browsers.

A CI pipeline typically stages execution:

1. Compile and run fast unit tests.
2. Run MVC slice tests for routing, binding, validation, and security.
3. Run integration tests with databases/containers.
4. Run browser E2E tests for selected core journeys.
5. Collect reports, screenshots, and traces on failure.

Full browser suites need not run on every single commit if costly; run smoke E2E checks on pull requests and full suites on schedule or pre-release, while keeping core flows protected regularly.

## 17. Common mistakes in end-to-end flow testing

| Mistake | Consequence | Improvement |
|---|---|---|
| Checking only that a button or method was called | Does not prove users receive the right outcome | Assert response, next page, and final persisted state |
| Using all mocks in a test labeled "end-to-end" | Real cross-layer integration remains untested | Run through MVC with real Services/Repositories for target flows |
| Using only MockMvc for JavaScript-heavy flows | Misses browser, focus, and JS bugs | Add selective browser E2E tests |
| Running H2 when production uses PostgreSQL without checking gaps | Misses SQL, data-type, and transaction bugs | Use Testcontainers with a compatible engine |
| Wrapping commit tests in an outer test transaction | Results may hide real commit boundaries | Let requests open own transactions and clean fixtures explicitly |
| Hardcoded shared test data | Parallel runs collide | Use isolated fixtures and unique IDs |
| Using `Thread.sleep()` | Slow tests that still suffer race conditions | Wait for URLs, responses, or UI conditions |
| Selectors tied to internal CSS classes | Minor styling tweaks break tests | Use roles, labels, or deliberate test IDs |
| Testing only happy paths | Misses validation, permission, and conflict bugs | Add high-risk failure scenarios |
| Calling live external services in CI | Flaky, costly tests with real side effects | Use WireMock, fake adapters, or dedicated sandboxes |

## 18. Workflow for building an end-to-end test

When adding an MVC feature, follow these steps:

1. Describe the journey from the user's perspective using Given–When–Then.
2. Identify the starting point, actions, responses, and final state to verify.
3. List MVC boundaries traversed and risks at each boundary.
4. Write unit tests for Model and Service rules.
5. Write MVC tests for routing, binding, validation, status, redirects, and error contracts.
6. Write integration tests against an appropriate database to verify durable persistence.
7. Add a browser E2E test for the core journey if UI or JavaScript significantly impacts behavior.
8. Add critical scenarios for authorization, errors, and conflicts.
9. Prepare independent fixtures, unique IDs, and safe cleanup.
10. Run tests in CI, capture failure evidence, and monitor execution time.

End-to-end user flow testing confirms that MVC components collaborate to accomplish meaningful tasks. Unit tests guard rules; MockMvc verifies web contracts; integration tests validate transactions and persistence; and browser E2E proves users can complete actions through a real interface. With clear test scopes, isolated data, and assertions covering both responses and final state, your suite catches integration bugs while staying fast and reliable enough to run regularly.
