# HTML, CSS, and Templates as Specifications of Visual Output

A web interface can be built by commanding the browser to create each element, attach each attribute, and update each visual style. Yet most modern interfaces are described declaratively: HTML specifies content structure and semantics, CSS specifies presentation rules, and templates combine structure with data to produce content per request.

These three layers allow developers to describe the desired interface rather than writing the entire sequence of screen-drawing commands. The browser or template engine interprets those descriptions, builds internal structures, and decides how to display them. This is a familiar example of declarative programming: source code states the desired result or rules, while the engine determines how to carry them out.

## 1. What Is a Declarative UI?

In declarative UIs, developers describe:

- Which content appears.
- How elements relate in a parent-child hierarchy.
- What semantic role each component carries.
- Which state causes content or attributes to change.
- Which rules govern colors, spacing, layout, and adaptation across screen sizes.

HTML example:

~~~html
<main>
  <h1>Course List</h1>
  <p>Select a course to view its contents.</p>
  <ul>
    <li>SQL Fundamentals</li>
    <li>Declarative Programming</li>
  </ul>
</main>
~~~

This snippet describes a main content region containing a heading, an introductory paragraph, and a list. The author does not call APIs to instantiate each node, append nodes to parents, and compute text coordinates. The browser parses the markup and constructs the DOM.

CSS example:

~~~css
main {
  max-width: 60rem;
  margin-inline: auto;
  padding: 1.5rem;
}

h1 {
  font-size: 2rem;
  line-height: 1.2;
}
~~~

CSS describes rules applied to elements matching selectors. The browser determines which elements match, computes final styles, and executes layout and paint.

Template example:

~~~html
<ul>
  {{#each courses}}
    <li>{{name}}</li>
  {{/each}}
</ul>
~~~

The template describes a repeating structure over `courses` data. The template engine produces markup matching the list at render time. The syntax above illustrates Handlebars style; other engines have their own syntax and escaping rules.

## 2. Three Layers with Distinct Responsibilities

| Layer | Core question | Role |
|---|---|---|
| HTML | What are the content and structure? | Creates elements, parent-child relationships, and semantics |
| CSS | How is the content presented? | Selects elements and applies visual rules |
| Template | How does structure vary with data? | Combines data, conditions, and loops to generate markup |

Example of a course card:

- HTML describes the title, summary, and link.
- CSS describes the card's border, spacing, and layout.
- The template pulls the title, summary, and URL from a course object.

Separating layers lets you change presentation without touching data, or change data without rewriting shared structure.

Layer separation does not mean each layer never depends on another. Templates emit HTML; CSS selectors rely on HTML structure; application state may decide which template renders. What must stay clear is that each layer owns a single category of decisions.

## 3. HTML Describes Structure and Semantics

HTML (HyperText Markup Language) is a markup language for describing web documents. It defines elements, attributes, and structural relationships. The browser parses HTML to build the Document Object Model (DOM).

Common elements:

| Element | Meaning |
|---|---|
| `main` | Primary content of the page |
| `header` | Introductory region of the page or a section |
| `nav` | Group of navigation links |
| `section` | Thematic grouping of content |
| `article` | Self-contained content distributable independently |
| `aside` | Tangentially related supplementary content |
| `footer` | Closing region of the page or a section |
| `form` | Form collecting user input |
| `button` | Control triggering an action |

Semantic elements describe the purpose of content rather than just creating generic boxes. For instance, using `button` for actions and `a` for navigation helps browsers, assistive technologies, and readers understand each element's role.

### 3.1. HTML Structure

Example:

~~~html
<article class="course-card">
  <header>
    <h2>SQL Fundamentals</h2>
    <p>Querying and organizing relational data.</p>
  </header>
  <a href="/courses/sql-basics">View course</a>
</article>
~~~

The resulting DOM can be pictured as:

~~~text
article.course-card
├── header
│   ├── h2
│   │   └── "SQL Fundamentals"
│   └── p
│       └── "Querying and organizing relational data."
└── a[href="/courses/sql-basics"]
    └── "View course"
~~~

The DOM is the object tree the browser constructs from the HTML document. JavaScript can inspect or modify this tree, yet initial HTML remains the input structural specification.

### 3.2. Semantics Matter More Than Class Names

A class like `course-card` mainly serves styling hooks or application selectors. It does not automatically grant semantics equivalent to `article`, `button`, or `nav`.

For example:

~~~html
<div class="button" onclick="save()">Save</div>
~~~

requires manually adding keyboard interactions, focusability, disabled states, and ARIA roles to behave like a button. Using the right element:

~~~html
<button type="button">Save</button>
~~~

lets the browser provide built-in behavior and baseline semantics. When an action needs handling, JavaScript can attach an event listener to the button.

## 4. CSS Describes Presentation Rules

CSS (Cascading Style Sheets) describes how elements are presented. A rule typically consists of a selector and one or more declarations:

~~~css
.course-card {
  border: 1px solid #d7dce2;
  border-radius: 0.75rem;
  padding: 1rem;
  background: white;
}

.course-card h2 {
  margin-block: 0 0.5rem;
  font-size: 1.25rem;
}
~~~

The selector identifies target elements; declarations specify desired properties and values. The browser finds matching elements and computes applied styles.

CSS does not require authors to calculate absolute coordinates for every element. You can declare layout relationships:

~~~css
.course-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1rem;
}
~~~

This rule requests a three-column grid with uniform spacing. The browser calculates actual dimensions based on the container, content, fonts, viewport, and related rules.

## 5. Cascade: Multiple Rules Acting Together

The name CSS highlights the cascade mechanism. One element can match many selectors, and multiple style sources can declare the same property. The browser must resolve which declaration wins.

Example:

~~~css
p {
  color: black;
}

.notice {
  color: navy;
}

#main-notice {
  color: darkgreen;
}
~~~

For this element:

~~~html
<p id="main-notice" class="notice">Notice</p>
~~~

the final color is usually `darkgreen` because an ID selector has higher specificity than class and element selectors, assuming declarations share the same origin, importance, and cascade layer.

### 5.1. Cascade Is More Than Specificity

Choosing the winning declaration considers multiple factors:

- Origin (such as browser user-agent styles, user styles, or author styles).
- Importance (normal declarations versus `!important`).
- Cascade layers, if used.
- Selector specificity.
- Scope proximity where scoped styles apply.
- Source order when earlier factors tie.

Therefore, do not reduce the cascade to "the more specific selector always wins." An `!important` declaration or cascade layer priority can alter the outcome.

### 5.2. Avoid Overly High Specificity

Deeply nested selectors or heavy reliance on IDs make overrides difficult:

~~~css
body main .page .content article.course-card h2 {
  color: navy;
}
~~~

A clear class is usually easier to reuse:

~~~css
.course-card__title {
  color: navy;
}
~~~

CSS architecture should keep selectors clear enough to manage without turning every change into a specificity arms race.

## 6. Inheritance, Box Model, and Layout

### 6.1. Inheritance

Some properties like `color` and `font-family` inherit from parent elements to children by default. Other properties like `margin`, `border`, and `padding` do not inherit automatically in the same way.

Example:

~~~css
body {
  color: #20242a;
  font-family: system-ui, sans-serif;
}
~~~

Descendant text inherits text color and font from `body` unless overridden by another rule. Inheritance reduces repetition of shared defaults.

### 6.2. Box Model

Each box element can be described by:

- Content: the inner content area.
- Padding: inner spacing around content.
- Border: the edge surrounding padding.
- Margin: outer spacing separating boxes.

Consistent box sizing can be configured:

~~~css
*,
*::before,
*::after {
  box-sizing: border-box;
}
~~~

With `border-box`, declared width and height include content, padding, and border. This usually makes sizing more predictable.

### 6.3. Flexbox and Grid

Flexbox suits one-dimensional layouts, such as items arranged in a row or column:

~~~css
.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}
~~~

Grid suits two-dimensional layouts spanning rows and columns:

~~~css
.dashboard {
  display: grid;
  grid-template-columns: 16rem minmax(0, 1fr);
  gap: 1.5rem;
}
~~~

In both cases, the author specifies distribution rules; the browser calculates exact positions and sizes.

## 7. Responsive Design as Conditional Rules

Interfaces must adapt across screen sizes. CSS media queries describe rules applied when environmental conditions match:

~~~css
.course-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1rem;
}

@media (max-width: 48rem) {
  .course-grid {
    grid-template-columns: 1fr;
  }
}
~~~

When the viewport narrows below the threshold, the grid switches to a single column. The author does not need to detect every resize event and recalculate coordinates in JavaScript.

Container queries allow styling based on a container's size rather than the full viewport:

~~~css
.course-list {
  container-type: inline-size;
}

@container (max-width: 32rem) {
  .course-card {
    padding: 0.75rem;
  }
}
~~~

Responsive CSS declares conditional rules. It does not guarantee a good layout at every size automatically; you must test long strings, enlarged fonts, zoom levels, touch devices, and real states.

## 8. Templates Combine Data and Structure

A template defines a reusable structure with placeholders substituted by data. A template engine takes the template and a data context, then generates HTML or a UI tree.

Handlebars template example:

~~~handlebars
<section class="course-list">
  <h1>{{pageTitle}}</h1>
  <ul>
    {{#each courses}}
      <li>
        <h2>{{name}}</h2>
        <p>{{summary}}</p>
        <a href="{{url}}">View course</a>
      </li>
    {{/each}}
  </ul>
</section>
~~~

Data context:

~~~json
{
  "pageTitle": "Featured Courses",
  "courses": [
    {
      "name": "SQL Fundamentals",
      "summary": "Learn to query relational data.",
      "url": "/courses/sql"
    },
    {
      "name": "Declarative Programming",
      "summary": "Describe results and rules.",
      "url": "/courses/declarative"
    }
  ]
}
~~~

The template engine iterates over `courses` and emits an `li` element per item. When a new course is added to the data, the same template renders the new entry without editing markup.

### 8.1. Templates Are Not Always Purely Declarative

Templates may support:

- Variable substitution.
- Conditionals.
- Loops.
- Includes or template inheritance.
- Custom helpers or functions.

When templates accumulate complex conditionals, calculations, and data lookups, they begin absorbing application logic. Move business decisions into data-processing layers or view models so templates focus primarily on presentation.

For example, instead of calculating discounted prices and purchase eligibility inside the template, the backend can prepare:

~~~json
{
  "displayPrice": "450.000 đ",
  "canPurchase": true,
  "purchaseLabel": "Buy course"
}
~~~

The template simply displays prepared values. This allows testing business logic independently of HTML.

## 9. Server-Side Rendering and Client-Side Rendering

Template engines can execute on the server or inside the browser.

### 9.1. Server-Side Rendering (SSR)

The server receives a request, fetches data, renders templates into HTML, and returns HTML to the browser:

~~~text
Request
   |
   v
Server fetches data
   |
   v
Template engine
   |
   v
HTML response
   |
   v
Browser parses HTML and renders
~~~

SSR delivers initial HTML content immediately in the response. The server handles rendering per request and associated data.

### 9.2. Client-Side Rendering (CSR)

The server may send an HTML shell plus JavaScript; the browser-side application fetches data and constructs the UI:

~~~text
HTML shell + JavaScript
          |
          v
Browser loads application
          |
          v
Fetch data
          |
          v
Render UI tree
          |
          v
DOM updates
~~~

CSR suits highly interactive applications, though initial content visibility can depend on JavaScript download and data-fetching latency.

### 9.3. Hydration

Some frameworks pre-render HTML on the server and then execute JavaScript on the client to attach interactive behavior onto the existing DOM. This process is called hydration.

Server and client must agree on initial structure and data. If the two sides render differently, hydration mismatches, UI flicker, or partial re-renders can occur.

SSR, CSR, and hydration are UI delivery strategies. They do not change the core principle that UI structure can be described by a tree or template.

## 10. How Does the Browser Interpret HTML and CSS?

Simplified pipeline:

~~~text
HTML source ---------> HTML parser ---------> DOM
                                              |
CSS source ----------> CSS parser ----------> CSSOM
                                              |
                                              v
                                      Style calculation
                                              |
                                              v
                                           Layout
                                              |
                                              v
                                            Paint
                                              |
                                              v
                                         Composite
                                              |
                                              v
                                           Screen
~~~

- The HTML parser turns markup into the DOM.
- The CSS parser constructs the style rule structure, commonly called the CSSOM.
- The browser combines DOM and CSSOM to compute applied styles.
- Layout determines box geometry and positions.
- Paint emits drawing commands for text, colors, borders, and images.
- Compositing combines layers into the final image.

This is a conceptual model; browsers optimize or interleave steps depending on changes and internal engines. For example, a change affecting only `transform` may follow a different path than a change altering layout dimensions.

## 11. Declarative UI vs. Imperative DOM Manipulation

The same list can be constructed via imperative DOM calls:

~~~javascript
const list = document.createElement("ul");

for (const course of courses) {
  const item = document.createElement("li");
  const title = document.createElement("h2");
  title.textContent = course.name;
  item.append(title);
  list.append(item);
}

document.querySelector("#content").append(list);
~~~

This is imperative: code explicitly specifies each step to create nodes, append children, and insert into the document.
The example assumes `courses` is a populated array and an element with id `content` exists in the document.

In the declarative approach, structure is described in HTML or a template:

~~~html
<ul>
  {{#each courses}}
    <li><h2>{{name}}</h2></li>
  {{/each}}
</ul>
~~~

The template engine determines how nodes or HTML are produced from the description. When data changes, the application re-renders the template or lets a framework update affected UI parts.

| Criterion | Imperative DOM manipulation | Declarative UI description |
|---|---|---|
| Focus | Sequence of node creation and mutation operations | UI structure corresponding to data/state |
| Updates | Developer manages each change manually | Renderer or framework computes required updates |
| Organization | DOM operations can become scattered | Structure groups cleanly in templates/components |
| Testing | Tracks actions and DOM state | Verifies output from data and state |
| Suitability | Small DOM tweaks or low-level APIs | Interfaces with structured layout and clear state |

Declarative code does not forbid imperative JavaScript. Click events, API calls, element focus, or library integrations still require actions. Declarativeness mainly manages how the UI reflects data and state.

## 12. Components and UI Trees

UI frameworks typically encapsulate structure into components. A component accepts props or input data, may manage state, and describes the UI tree to display.

JSX example:

~~~jsx
function CourseCard({ course }) {
  return (
    <article className="course-card">
      <h2>{course.name}</h2>
      <p>{course.summary}</p>
      <a href={course.url}>View course</a>
    </article>
  );
}

function CourseList({ courses }) {
  return (
    <div className="course-list">
      {courses.map(course => (
        <CourseCard key={course.id} course={course} />
      ))}
    </div>
  );
}
~~~

Components describe structure from props. The framework creates or updates corresponding DOM nodes when inputs or state change.

JSX is a syntax extension compiled into JavaScript calls; it is not plain HTML. Even so, component code remains declarative in style because functions return a UI tree description instead of executing every DOM operation directly.

### 12.1. State and UI

A common mental model:

\[
\text{UI} = f(\text{props}, \text{state})
\]

The interface is the output of a description function over inputs and state. When state changes, the framework schedules a re-render and determines needed updates.

Example:

~~~jsx
import { useState } from "react";

function Counter() {
  const [count, setCount] = useState(0);

  return (
    <section>
      <p>Count: {count}</p>
      <button onClick={() => setCount(count + 1)}>
        Increment
      </button>
    </section>
  );
}
~~~

The JSX describes the UI from `count`. The event handler remains an imperative callback invoked on user interaction; it updates state. The framework handles syncing the new state to the DOM.

Do not view declarative UI as devoid of logic. Event logic and state transitions still exist; declarativeness separates describing UI results from low-level DOM-update mechanics.

## 13. HTML Semantics and Accessibility

A visually accurate UI is not necessarily usable via keyboard or assistive technology. Semantic HTML is part of the UI contract.

Form example:

~~~html
<form>
  <label for="email">Email address</label>
  <input
    id="email"
    name="email"
    type="email"
    autocomplete="email"
    required
  >
  <button type="submit">Sign up</button>
</form>
~~~

The `label` is linked to the `input` via `for` and `id`. `type="email"` and `required` enable browsers to supply semantics and baseline validation.

Key principles:

- Use headings to reflect content hierarchy, not merely for large text.
- Use `button` for actions and links (`a`) for navigation.
- Associate `label`s with inputs.
- Ensure keyboard focus remains clearly visible.
- Never rely on color alone to convey status.
- Provide appropriate alternative text for meaningful images.
- Verify color contrast and text zoom resilience.

HTML attributes like `required` or `type="email"` do not replace server-side validation. Submitted data must still be verified at the authoritative layer.

## 14. Templates and Output Safety

Template engines inject user-supplied data into HTML. Without context-appropriate escaping, data can be interpreted as markup or JavaScript, causing Cross-Site Scripting (XSS).

Dangerous input example:

~~~text
<img src=x onerror=alert(1)>
~~~

Inserted as raw HTML, the browser can create an element and execute the event handler. Rendered as escaped text, angle brackets display safely as literal characters rather than creating HTML nodes.

Principles:

- Rely on the template engine's default auto-escaping.
- Do not disable escaping for untrusted data.
- If rich HTML rendering is needed, sanitize with a dedicated library and an allowlist policy.
- Escape according to context—HTML text, attribute, URL, or JavaScript; one escaping mode does not protect every context.
- Never concatenate user input into inline scripts or event handlers.
- Validate URLs before placing them in `href` or `src`, especially against unexpected schemes.

Helper names and escaping syntax depend on the template engine. Verify default behavior rather than assuming every bracket is handled automatically.

## 15. Declarative Forms and Validation

HTML supports baseline input constraints via attributes:

~~~html
<form>
  <label for="age">Age</label>
  <input
    id="age"
    name="age"
    type="number"
    min="18"
    max="120"
    required
  >
  <button type="submit">Submit</button>
</form>
~~~

The markup describes data type and basic bounds. The browser can validate before submitting the form.

However, client-side validation can be bypassed or forged. The server must re-validate all critical inputs, authorization, and business rules. HTML constraints mainly improve input ergonomics.

CSS can present these states:

~~~css
input:invalid {
  border-color: #b42318;
}

input:focus-visible {
  outline: 3px solid #2563eb;
  outline-offset: 2px;
}
~~~

Pseudo-classes like `:invalid` and `:focus-visible` describe styles based on element state without JavaScript toggling classes on every transition.

## 16. Organizing CSS with Design Tokens

When many components share colors, spacing, and typography, CSS custom properties can define shared design tokens:

~~~css
:root {
  --color-text: #20242a;
  --color-primary: #2457c5;
  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 1rem;
  --radius-card: 0.75rem;
}

.course-card {
  color: var(--color-text);
  border-radius: var(--radius-card);
  padding: var(--space-3);
}

.course-card a {
  color: var(--color-primary);
}
~~~

Design tokens centralize design values into a shared source. Changing a brand color or spacing scale updates dependent components through those variables.

Custom properties can also be scoped to components or switched by theme:

~~~css
[data-theme="dark"] {
  --color-text: #f4f5f7;
  --color-primary: #9bb8ff;
}
~~~

Theme is a presentation state. Setting an attribute on a root element lets CSS apply the corresponding token values.

## 17. Performance: UI Changes Carry Different Costs

The browser must recompute parts of the UI when the DOM, CSS, or viewport dimensions change. Operations can trigger:

- Style recalculation: recomputing applied styles.
- Layout/reflow: recalculating dimensions and positions.
- Paint: redrawing affected regions.
- Composite: combining layers.

Changing width or font size can affect layout across many elements. Changing `transform` or `opacity` can often be handled during compositing when conditions allow, though GPU-only handling is not guaranteed in every case.

Practical habits:

- Prefer CSS layout like Grid and Flexbox over computing coordinates in JavaScript.
- Avoid needlessly complex selectors.
- Avoid interleaving layout reads with style writes, which triggers layout thrashing.
- Size images appropriately and declare `width`/`height` to reduce layout shifts.
- Animate only properties compatible with smooth performance and accessibility.
- Measure using browser performance tools before optimizing.

Declarative does not automatically mean fast. Engines optimize heavily, yet massive DOMs, complex CSS, or unnecessary re-renders still incur significant cost.

## 18. Testing Declarative UIs

Testing should cover structure, styling, data, and behavior.

### 18.1. Testing HTML and Templates

- Does empty data render an appropriate empty state?
- Do long lists render completely?
- Are values containing special characters escaped properly?
- How are missing or invalid URLs handled?
- Do all conditional branches emit valid markup?

### 18.2. Testing CSS and Responsiveness

- Check across narrow, medium, and wide viewports.
- Test long text, unbreakable words, and enlarged fonts.
- Verify light/dark themes if supported.
- Inspect hover, focus, disabled, and invalid states.
- Test on target browsers and touch devices.

### 18.3. Testing Accessibility

- Navigate the entire flow via keyboard alone.
- Check heading order and landmarks.
- Verify labels, accessible names, and control states.
- Combine automated checks with manual screen-reader verification.
- Check color contrast and focus visibility.

### 18.4. Visual Regression

Screenshots can be compared across builds to catch unintended changes. Control viewport dimensions, fonts, fixture data, capture timing, and browser environment to minimize false diffs.

Visual tests do not replace semantic or behavioral tests. Two pages can look identical visually while one breaks heading hierarchy, labels, or keyboard interactions.

## 19. When Are HTML, CSS, and Templates Not Enough?

Declarative markup and styles excel at structure and presentation, yet not every interaction can be solved by markup and CSS alone.

JavaScript or application logic remains necessary for:

- Calling APIs and processing responses.
- Managing complex state.
- Coordinating multi-step interaction flows.
- Handling custom events.
- Synchronizing data with servers.
- Integrating hardware or browser APIs.

A solid design keeps UI description inside HTML/CSS/templates or components, while behavior and business rules live in appropriate layers. JavaScript updates state; the renderer synchronizes the UI with that state.

CSS also has limits. It can reflect element states and viewport conditions, yet selectors or animations must not substitute for business logic requiring validation and control.

## 20. Workflow for Building a Page Declaratively

A practical workflow:

1. Identify the content and purpose of each page region.
2. Select HTML elements with appropriate semantics.
3. Design the data contract the template or component receives.
4. Write templates for populated, empty, error, and loading states.
5. Define CSS tokens and layout rules.
6. Add responsive rules by viewport or container.
7. Identify interactive behavior and required state.
8. Ensure output escaping and URL validation.
9. Test semantics, keyboard navigation, responsiveness, and visual output.
10. Profile performance and verify on target browsers.

## 21. Conclusion

HTML describes content structure and semantics; CSS describes presentation rules; templates combine data with structure to generate interfaces for each case. Browsers parse HTML and CSS, build the DOM/CSSOM, calculate styles, compute layout, and paint. Template engines or UI frameworks generate markup or UI trees from data and state.

Seen through declarative programming, developers specify the desired structure, rules, and visual outcomes, while engines handle turning those specifications into pixels and interactions. To make this approach reliable, use semantic HTML, manage the cascade cleanly, keep business logic out of templates, protect output against injection, test accessibility, and measure performance. JavaScript remains essential for behavior and state transitions, without requiring manual DOM management whenever the renderer can derive updates from the UI description.
