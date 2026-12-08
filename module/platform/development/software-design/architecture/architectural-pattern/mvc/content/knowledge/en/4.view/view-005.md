# Templates, Layouts, and Reusable UI Components

A web application often has multiple pages sharing the same header, navigation bar, footer, notification styling, and elements such as buttons, status badges, or info cards. If every page rewrites the entire HTML structure on its own, the UI quickly becomes inconsistent and every design change requires editing many places.

In the Model–View–Controller (MVC) pattern, the **View** is responsible for presenting data and providing ways for users to interact. You can organize the View using **templates**, **layouts**, **partials**, and **components** to reuse UI structure. These patterns give pages a shared visual language, reduce duplicate markup, and make UI changes easier to manage.

This lesson uses a task management application and Thymeleaf with Spring MVC for illustration. The concepts of templates, layouts, and components also apply to other UI rendering technologies.

## 1. View and Presentation Responsibility

The View is the interface users observe and interact with. In a server-rendered MVC application, the View is usually a template rendered into HTML on the server. In applications with a separate frontend, the View can be browser-side components receiving data from an API.

The View typically handles:

- Presenting data supplied by the Controller or application layer.
- Organizing page structure, content areas, navigation, and UI elements.
- Displaying states such as loading, empty data, success, or errors.
- Providing interactive controls such as links, buttons, and forms.
- Supporting accessibility, multiple screen sizes, and multiple languages.

The View should not decide business rules on its own. For example, the UI may display a **Complete** button while a task is in progress, yet the server must still verify permissions and state before accepting the request. Hiding a button merely aligns the UI with current state; it is not a business protection mechanism.

In a layered MVC application, the Controller fetches data from use cases, prepares a ViewModel, and passes it to the View. A ViewModel is data selected and formatted for presentation needs, not necessarily a Domain Model or ORM entity.

```mermaid
flowchart LR
    U[User] --> C[Controller]
    C --> A[Application Service]
    A --> M[Business Model]
    M --> A
    A --> C
    C -->|ViewModel| V[View / Template]
    V -->|HTML| U
```

The diagram illustrates a server-side HTML rendering flow. With a standalone frontend, the Controller can return a JSON Response DTO and the frontend uses that data to render the View.

## 2. Four Concepts: Template, Layout, Partial, and Component

These terms are often used close together, yet they describe different levels of reuse.

| Concept | Role | Example |
|---|---|---|
| **Template** | Page or UI section blueprint with slots for dynamic data | Task detail page template |
| **Layout** | Shared structural frame wrapping multiple pages | Header, navigation, content region, and footer |
| **Partial** | Small UI snippet extracted for inclusion in multiple templates | Breadcrumb, notice banner, pagination bar |
| **Component** | UI unit with a relatively clear responsibility and usage contract | Button, status badge, task card, confirmation dialog |

One page can combine all four levels. The layout provides the outer frame; the template defines page-specific content; partials and components fill specific areas or behaviors.

```mermaid
flowchart TB
    L[Shared Layout]
    L --> H[Header and navigation]
    L --> N[Notifications]
    L --> C[Content area]
    L --> F[Footer]
    C --> T[Page Template]
    T --> P[Filter Partial]
    T --> K[Task Card Component]
    K --> B[Status Badge Component]
```

This is a conceptual structure, not a mandatory rule on file or directory counts. Depending on the framework, a component can be a template fragment, custom tag, class, or UI unit combining markup, styles, and display logic.

## 3. Layout: Keeping the Page Frame Consistent

A layout defines the structure surrounding the content of multiple pages. For example, task list, detail, and edit pages share the same header, navigation bar, notification area, and footer.

```text
+--------------------------------------------------+
| Logo                 Navigation Bar       Account|
+--------------------------------------------------+
| Breadcrumb                                        |
+--------------------------------------------------+
| Notifications                                     |
+--------------------------------------------------+
|                                                  |
|            Page-specific content                 |
|                                                  |
+--------------------------------------------------+
| Footer                                           |
+--------------------------------------------------+
```

Layouts help:

- Keep navigation structure and content regions in one place.
- Maintain consistent spacing, widths, typography, and shared regions.
- Update headers or footers once across many pages.
- Separate overall structure from page-specific business content.

Do not cram everything into the layout. The layout should expose intentional regions such as `pageTitle`, `breadcrumbs`, `content`, and `scripts`. Each specific page decides the content of those regions.

### Layout Example with Thymeleaf

A straightforward approach is using fragments for header and footer, then including them in page templates. The example below assumes fragments are stored under `templates/fragments/`.

```html
<!-- templates/fragments/header.html -->
<header th:fragment="siteHeader">
    <a th:href="@{/tasks}" class="brand">Task Management</a>
    <nav aria-label="Primary navigation">
        <a th:href="@{/tasks}">Tasks</a>
        <a th:href="@{/reports}">Reports</a>
    </nav>
</header>
```

```html
<!-- templates/fragments/footer.html -->
<footer th:fragment="siteFooter">
    <p>&copy; 2026 - Task Management Application</p>
</footer>
```

Page templates include these fragments:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title th:text="${page.pageTitle}">Tasks</title>
</head>
<body>
    <div th:replace="~{fragments/header :: siteHeader}"></div>

    <main id="main-content">
        <h1 th:text="${page.pageTitle}">Task List</h1>
        <section aria-label="Task list">
            <th:block th:each="task : ${page.tasks}">
                <div th:replace="~{fragments/task-card :: taskCard(task=${task})}"></div>
            </th:block>
        </section>
    </main>

    <div th:replace="~{fragments/footer :: siteFooter}"></div>
</body>
</html>
```

This snippet demonstrates fragment composition. When an application has multiple layouts or needs replaceable content slots per page, use the framework's layout mechanism or an appropriate layout dialect. Avoid building a complex template inheritance system if a few fragments already meet your needs.

## 4. Partial: Extracting Small UI Regions

A partial is a template slice reused across multiple locations. It usually focuses on a single display region and does not own an entire page.

Common partials include:

- Breadcrumb trail indicating current location.
- Success or error notification block.
- Filter panel and search bar.
- Data table or pagination controls.
- Empty state when no records exist.
- Confirmation block or brief instructions.

Example notification fragment:

```html
<!-- templates/fragments/feedback.html -->
<div th:fragment="notice(message, kind)"
     class="notice"
     th:classappend="${kind}"
     role="status">
    <p th:text="${message}">Notification</p>
</div>
```

Templates can include the fragment with parameters:

```html
<div th:replace="~{fragments/feedback :: notice(
        message=${noticeMessage}, kind='success')}"></div>
```

Fragments receive display data and render content. They should not query the database or call business logic themselves. If extra data is needed, the Controller or application layer should prepare it and place it in the View's contract.

## 5. Component: UI Unit with a Clear Contract

A component is a UI piece with a specific responsibility that can be reused. A good component typically defines:

- **Purpose:** solves a clear presentation or interaction need.
- **Inputs:** data or attributes required for display.
- **Outputs or events:** links, actions, or callbacks the component provides, if any.
- **States:** display states such as default, loading, disabled, or error.
- **Presentation rules:** consistent HTML structure, labels, accessibility, and styling.

For instance, a task status badge can accept status values prepared by the Controller:

```html
<!-- templates/fragments/task-status.html -->
<span th:fragment="taskStatus(label, style)"
      class="status-badge"
      th:classappend="${style}"
      th:text="${label}">
    In progress
</span>
```

A detail template invokes the component:

```html
<div th:replace="~{fragments/task-status :: taskStatus(
        label=${task.statusLabel}, style=${task.statusStyle})}"></div>
```

Here, `statusLabel` and `statusStyle` are presentation data. The Controller or ViewModel mapper converts domain status into a label and display style; `statusStyle` should come from an allowed set of CSS values, never arbitrarily from request input. The component does not decide which status transitions are allowed.

### Input Contracts Should Be Small and Clear

A task card component might need `title`, `assigneeName`, `dueDateLabel`, `statusLabel`, and `detailUrl`. Avoid passing an entire ORM entity if the component only needs a few values. Small contracts keep components loosely coupled and easy to reuse across pages.

When a component accumulates too many parameters, check whether it is taking on multiple responsibilities. Split it into smaller components or pass a dedicated ViewModel object tailored to the component.

## 6. Example: Reusing a Task Card

Suppose both the task list page and dashboard need to display a card showing title, assignee, due date, and status. Instead of writing two nearly identical HTML blocks, define one fragment.

```html
<!-- templates/fragments/task-card.html -->
<article th:fragment="taskCard(task)" class="task-card">
    <h2>
        <a th:href="${task.detailUrl}"
           th:text="${task.title}">Prepare report</a>
    </h2>

    <p>
        Assignee:
        <span th:text="${task.assigneeName}">An</span>
    </p>

    <p>
        Due date:
        <time th:datetime="${task.dueAtIso}"
              th:text="${task.dueDateLabel}">20/11/2026</time>
    </p>

    <div th:replace="~{fragments/task-status :: taskStatus(
            label=${task.statusLabel}, style=${task.statusStyle})}"></div>
</article>
```

The list page iterates over ViewModel data:

```html
<section aria-label="Task list">
    <th:block th:each="task : ${tasks}">
        <div th:replace="~{fragments/task-card :: taskCard(task=${task})}"></div>
    </th:block>
</section>
```

The dashboard can call the same fragment with another prepared dataset. Both pages share card presentation while each retains control over its section heading, filters, and layout.

The card's ViewModel can be a simple record:

```java
public record TaskCardView(
        String title,
        String assigneeName,
        String dueAtIso,
        String dueDateLabel,
        String statusLabel,
        String statusStyle,
        String detailUrl) {
}
```

A data mapper can build `TaskCardView` from the Domain Model and related info. Thus, the template does not need to know entity structure, how assignees are queried, or how business rules are interpreted.

## 7. Organizing View Files for Discoverability and Scalability

Folder names and file layout should reflect how the team searches, owns, and updates the UI. An example structure:

```text
templates/
├── layouts/
│   └── main.html
├── fragments/
│   ├── header.html
│   ├── footer.html
│   ├── feedback.html
│   ├── task-card.html
│   └── task-status.html
└── tasks/
    ├── list.html
    ├── detail.html
    └── form.html
```

Where:

- `layouts/` holds shared page frames if the project uses dedicated layouts.
- `fragments/` holds UI regions reused across multiple pages.
- `tasks/` groups templates by feature or UI domain.

This is just one way to organize files. Large projects may group components by feature so UI pieces for a capability sit together. Small projects may keep a flatter structure. The goal is making it easy for readers to locate page templates, shared components, and corresponding styles.

Do not create a partial just to wrap a single simple HTML tag if it appears only once and carries no distinct meaning. Over-abstraction makes rendering flows hard to follow because readers must jump through many files for a tiny UI snippet.

## 8. Data Contract Between Controller and View

The View needs to know which data is provided, what attribute names are used, and which states can appear. A good ViewModel contains only the information needed for presentation.

Example ViewModel for a list page:

```java
public record TaskListView(
        String pageTitle,
        List<TaskCardView> tasks,
        boolean hasTasks,
        String emptyMessage,
        int currentPage,
        int totalPages) {
}
```

The Controller or Application Service prepares the ViewModel and returns the template name:

```java
@GetMapping
public String list(Model model) {
    TaskListView page = taskQueryService.getTaskList();
    model.addAttribute("page", page);
    return "tasks/list";
}
```

The template reads data from that contract:

```html
<main>
    <h1 th:text="${page.pageTitle}">Tasks</h1>

    <section th:if="${page.hasTasks}">
        <th:block th:each="task : ${page.tasks}">
            <div th:replace="~{fragments/task-card :: taskCard(task=${task})}"></div>
        </th:block>
    </section>

    <p th:unless="${page.hasTasks}"
       th:text="${page.emptyMessage}">
        No tasks yet.
    </p>
</main>
```

In Spring MVC, `org.springframework.ui.Model` is the attribute container used by the Controller to transfer data to the View. It is not the Domain Model. The `TaskListView` object in the example is the specific ViewModel used by the template.

Data contracts should be stable and clearly named. When renaming an attribute, update both the ViewModel producer and the templates consuming it. For widely reused components, document required inputs, optional inputs, and default values.

## 9. Principles for Maintainable Component Design

### One Clear Presentation Responsibility

A component should solve one specific need. A badge displays status; a card displays a task summary; a pagination bar navigates data pages. The more unrelated jobs a component takes on, the harder it becomes to reuse.

### Data Flows In Through Explicit Contracts

Prefer passing the data a component needs rather than letting the component look up data from session, request, or repositories. This makes the component usable across pages and testable with sample data.

### Keep Business Rules Out of Templates

Conditions like `task.status == 'COMPLETED'` can be used to choose a display label, but rules permitting state transitions must be enforced in the Model or business layer. Avoid putting long, complex business expressions into templates.

### Avoid Reverse Dependencies Between Components

Small components should not depend on a specific parent page or read global variables from an outer template. Pass required data and callbacks through explicit contracts. In Thymeleaf, fragment parameters express these dependencies.

### Customizable Without Breaking Structure

If a component needs variable inner content, define content regions or slots as supported by the framework. Avoid piling on Boolean flags such as `showIcon`, `showBorder`, `compact`, `large`, `specialMode` if they obscure the contract. Use named variants such as `size="compact"` or split components when two cases differ structurally.

### Reuse at the Right Level

Create a component when there is a stable recurring pattern, distinct meaning, or need for standardization. If two UI blocks look alike across a few tags but will evolve for different requirements, keeping them separate can be easier to maintain.

## 10. Accessibility and Rendering Safety

A good reusable component must preserve experience quality everywhere it appears.

**Semantic HTML:** Use proper elements such as `nav`, `main`, `header`, `footer`, `button`, `form`, and `label`. Avoid using `div` for everything when HTML already offers an element expressing the exact meaning.

**Keyboard operability:** Buttons and links must be focusable and activatable via keyboard. Do not remove focus outlines without providing an equally clear visual alternative.

**Labels and descriptions:** Every input field must have a properly linked label. Errors must be tied to their fields with messages clear enough for users to fix them.

**Contrast and state:** Color must not be the sole signal. Status badges need text labels; dynamic updates should be detectable by assistive technologies when appropriate.

**Escaping data:** User-entered data must be escaped for HTML context. In Thymeleaf, `th:text` escapes text content; use raw HTML insertion only when content is sanitized and genuinely required. Never insert untrusted strings into attributes, JavaScript, or URLs without context-appropriate handling.

**Do not rely on UI for security:** Hiding links or buttons does not replace server-side permission checks. Do not put secret tokens or sensitive data into the ViewModel if the UI does not need them.

## 11. Responsive Design, Localization, and Data Formatting

Layouts and components appear across many pages and devices, so design them to adapt to available display space.

- Use flexible layouts such as Flexbox or CSS Grid rather than hardcoding every width in pixels.
- Test content with long titles, long user names, narrow viewports, or zoomed text.
- Ensure menus, forms, and tables remain usable on touchscreens and via keyboard.
- Place UI strings into message/resource bundles to support multiple languages.
- Format dates, times, and numbers by locale in the presentation layer; keep domain data in meaningful types like `Instant`, `LocalDate`, or `BigDecimal`.

For example, the ViewModel can supply `dueDateLabel` formatted for the current locale while keeping `dueAtIso` for standard `datetime` attributes. Avoid storing formatted date strings in the business Model, since display conventions vary by language and time zone.

## 12. Testing Views and Components

UI testing should verify both content and contracts. Tests can be divided into levels:

1. **Template or fragment tests:** verify input data renders properly and both populated and empty branches work.
2. **Component tests:** verify labels, links, attributes, and states render accurately across datasets.
3. **MVC integration tests:** invoke endpoints, verify the selected template, confirm expected ViewModel data, and check key HTML structure in the response.
4. **Browser tests:** verify navigation, forms, keyboard interaction, responsiveness, and error messages in a realistic user environment.

For instance, a task card component should be tested with normal titles, long titles, missing assignees, and varying due dates and statuses. A list page needs tests for both multiple tasks and empty data.

You do not need to re-test every piece of static HTML on every page if shared components are already tested at an appropriate level. Still, include integration tests to verify that pages wire the right components and pass the right data.

## 13. Common Mistakes When Reusing UI

| Mistake | Consequence | Improvement |
|---|---|---|
| Copying full header and footer into every page | UI quickly becomes inconsistent | Move shared structure into layouts or fragments |
| Component queries data itself | Hard to test, unclear where data comes from | Prepare data in Controller or application layer and pass it in |
| Passing full ORM entities to every component | Components tightly coupled to storage structure | Create small ViewModels tailored to presentation needs |
| Templates containing extensive business conditions | Rules scattered and hard to protect | Move business decisions back to Model or Service |
| One component with too many parameters and modes | Hard-to-understand contract, difficult to change | Split responsibilities or name variants clearly |
| Creating partials for every minor HTML tag | Template flow becomes fragmented | Extract only when meaningful, repeated, or independently testable |
| Using color alone to indicate state | Hard for users to distinguish and inaccessible to screen readers | Combine color with text labels and proper semantics |
| Using raw HTML with untrusted data | Can lead to XSS | Escape data by context and sanitize HTML if required |

## 14. Workflow for Designing a Reusable View

When building a new page, you can follow this sequence:

1. Identify what information users need to see and what actions they need to take on the page.
2. Define the ViewModel with required fields, empty state, and error state.
3. Check existing layouts, partials, or components that can fulfill the needs.
4. If a UI pattern will be reused reliably, define a component with clear inputs and responsibility.
5. Build the page template combining layout and components.
6. Check semantic HTML, accessibility, data escaping, responsiveness, and translations.
7. Test fragments, components, and MVC flow to verify data is passed correctly.

When modifying a shared component, check the pages using it and verify the change does not break its input contract or established presentation.

Templates, layouts, partials, and components organize the View at different levels. Layouts keep the page frame consistent; templates assemble a page's content; partials and components encapsulate reusable UI areas. When the View receives a clear data contract, stays focused on presentation, and maintains accessibility and safety, an MVC UI stays easy to evolve while remaining consistent across features.
