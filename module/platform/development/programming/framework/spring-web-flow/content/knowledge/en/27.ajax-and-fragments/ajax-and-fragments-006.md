# View Technology Requirement: Fragment Rendering Support

On a search screen, users may paginate results, change filters, or update a table without reloading the whole page. Spring Web Flow supports this interaction using **Ajax events** and the **`<render fragments="..."/>`** tag. However, declaring `<render>` in a flow only tells Web Flow **which parts need updating**. To return that exact HTML, the view technology and view resolver must know how to locate, render in isolation, and return the matching fragments.

This is the central requirement of this lesson: **the view technology must support fragment rendering**. A normal HTML/JSP page can render the whole page, yet does not automatically know how to slice out a region to return separately for Ajax. With Spring MVC, you can use specialized Thymeleaf integration or a Tiles-based view layout; with JSF, you need its component tree and JSF-specific Ajax handler.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why Ajax partial responses require a view technology that supports fragment rendering.
2. Distinguish Ajax transport, fragment selection in the flow, and the ability to render part of a view.
3. Use `<render fragments="..."/>` in a transition to request updating a region of the current view.
4. Configure Thymeleaf with `AjaxThymeleafViewResolver` and `FlowAjaxThymeleafView`.
5. Identify fragments via `th:fragment` or DOM selectors and attach proper DOM `id` attributes.
6. Understand how Tiles maps fragments to attributes in a view definition.
7. Recognize the limits of regular JSP resolvers and how JSF handles Ajax via the component tree.
8. Diagnose issues when the server returns a full page, a fragment is not found, or the browser fails to replace the target region.
9. Test both the response content and the updated DOM region.

## 2. What Does Partial Rendering Actually Require?

A single fragment update involves at least four coordinated parts:

1. **The client** fires an Ajax request tied to a flow event, such as `nextPage`.
2. **Spring Web Flow** processes the event, runs actions, and determines which fragments to render.
3. **The view resolver/view implementation** understands the template structure, selects the right fragments, and produces an HTML response containing only those parts.
4. **The client-side Ajax handler** receives the response and replaces the corresponding DOM region's content.

`<render>` only solves fragment selection inside the flow. It does not turn a regular JSP resolver into a fragment renderer, nor does it generate JavaScript to swap the DOM.

```mermaid
flowchart TD
    A["User clicks Next"] --> B["Ajax client sends nextPage event"]
    B --> C["Spring Web Flow handles transition"]
    C --> D["<render fragments='hotelResults'>"]
    D --> E["View resolver picks fragment-capable view"]
    E --> F["View renders hotelResults fragment alone"]
    F --> G["Ajax handler receives HTML fragment"]
    G --> H["Replaces DOM region with matching id"]
```

If any link in the chain lacks fragment support, the application commonly hits one of these errors:

- The server returns a full HTML document instead of the updated region.
- The server does not recognize the fragment name or cannot render it in isolation.
- The client receives the fragment but cannot locate the DOM element to replace.
- The request is detected as Ajax, yet the view still performs full-page rendering.

### 2.1. View Technology Requirements

A suitable view must be able to:

- Organize the page into parts that can be referenced independently.
- Know the name or selector of the part to render.
- Render that part using the flow's current model.
- Return HTML fragments in a format understood by the Ajax client.

For example, with Thymeleaf, `th:fragment` names template sections, and the Web Flow-integrated view extracts fragments on demand. With Tiles, each attribute in a definition can be rendered individually. With JSF, the component tree and Ajax render targets provide the corresponding mechanism within the JSF ecosystem.

### 2.2. View Resolver Requirements

The view resolver must instantiate the right `View` type for Ajax requests. If the resolver always creates a view that only renders the whole template, that view has no way to handle the fragment list requested by Web Flow.

With Thymeleaf, use `AjaxThymeleafViewResolver` and `FlowAjaxThymeleafView`. With Tiles, use `AjaxUrlBasedViewResolver` and `FlowAjaxTiles3View` per Spring Web Flow configuration. Using the right template engine while keeping the default resolver registered can prevent partial rendering from working.

### 2.3. Client Requirements

The client must:

- Send the right event and flow execution URL.
- Send the request using an Ajax mechanism recognized by `AjaxHandler`.
- Receive the fragment response.
- Replace the exact DOM element marked with the matching ID.

A request with a header or library name containing "ajax" is not guaranteed to be recognized by Spring Web Flow under the protocol your current handler supports. If using a library other than Spring JavaScript, integrate a matching `AjaxHandler`.

## 3. Distinguishing Three Frequently Confused Concepts

| Concept | Responsible component | Question answered |
| --- | --- | --- |
| Ajax request/transport | Browser, JavaScript, `AjaxHandler` | Is this an Ajax request and does the response need a special redirect? |
| Fragment selection | Flow definition, `<render>` | Which regions should be updated after this event? |
| Fragment rendering | View technology, view implementation, view resolver | How is HTML generated solely for those regions? |

For instance, sending an event with fetch or jQuery is not enough to make a view render partially. Likewise, Thymeleaf supports fragment rendering in Spring MVC, yet a Web Flow app still needs the integrated resolver/view so Web Flow passes along the requested fragment list.

## 4. Declaring Fragments in the Flow

In Spring Web Flow, `<render>` is placed inside a `view-state` transition:

```xml
<view-state id="reviewHotels" view="hotels/review">
    <transition on="nextPage">
        <evaluate expression="searchCriteria.nextPage()" />
        <render fragments="hotelResults" />
    </transition>
</view-state>
```

When the `nextPage` event occurs:

1. `searchCriteria.nextPage()` updates the current page.
2. `<render fragments="hotelResults"/>` requests rendering the `hotelResults` fragment.
3. The transition has no `to` attribute, so the flow remains in `reviewHotels`.
4. The view is re-rendered as a partial response if the request and view stack support it.

Multiple fragments can be requested as a comma-separated list:

```xml
<transition on="applyFilters">
    <evaluate expression="searchCriteria.applyFilters()" />
    <render fragments="filterSummary,hotelResults,resultCount" />
</transition>
```

Names in `fragments` must match how the view technology registers fragments. With Thymeleaf, they are usually `th:fragment` names; with Tiles, they can be attribute names in a definition. Do not assume the state name or template filename doubles as a fragment name.

### 4.1. Same-State Event Handlers

A transition without `to` is an event handler: it executes actions and re-renders the current view. When combined with `<render>`, Web Flow can render only the specified regions.

```xml
<view-state id="editSearch" view="hotels/search">
    <transition on="changeSort">
        <set name="searchCriteria.sortBy"
             value="requestParameters.sortBy" />
        <render fragments="sortControl,hotelResults" />
    </transition>
</view-state>
```

If a transition has `to` to move to another state, that is navigation to a new view-state. Design screen transitions and same-screen partial updates separately; do not treat `<render>` as a replacement for navigation.

## 5. Thymeleaf Example: Marking Fragments in Templates

Thymeleaf supports partial template rendering. With Spring Web Flow, a fragment needs a name for the flow to reference and a DOM ID so the client can swap the right region.

```html
<!DOCTYPE html>
<html xmlns:th="http://www.thymeleaf.org">
<head>
    <title>Find Hotels</title>
</head>
<body>
    <main>
        <h1>Find Hotels</h1>
        <section id="hotelResults" th:fragment="hotelResults">
            <p th:text="|Page ${searchCriteria.page}|">Page 1</p>
            <ul>
                <li th:each="hotel : ${hotels}"
                    th:text="${hotel.name}">Sample Hotel</li>
            </ul>
        </section>
    </main>
</body>
</html>
```

In this example:

- `th:fragment="hotelResults"` is the fragment name requested by the flow.
- `id="hotelResults"` is the DOM ID the client can use to replace the HTML region.
- `hotels` and `searchCriteria` are the model data used by the template to render.

Thymeleaf + Spring Web Flow integration documentation requires the target fragment to carry an `id` attribute so browser-side Spring JavaScript can swap the markup. The fragment name and DOM ID can match for easier maintenance.

### 5.1. Using a DOM Selector Instead of th:fragment

If a template already has stable IDs, elements can be selected via a DOM selector:

```xml
<transition on="nextPage">
    <evaluate expression="searchCriteria.nextPage()" />
    <render fragments="[//section[@id='hotelResults']]" />
</transition>
```

Corresponding template:

```html
<section id="hotelResults">
    <ul>
        <li th:each="hotel : ${hotels}"
            th:text="${hotel.name}">Sample Hotel</li>
    </ul>
</section>
```

With the selector approach, `th:fragment` is unnecessary. Ensure the selector matches exactly one stable region and that your view implementation supports the selector syntax you use.

### 5.2. Nested Fragments

A page may have a larger results container and a smaller result counter:

```html
<section id="searchPanel" th:fragment="searchPanel">
    <div id="resultCount" th:fragment="resultCount">
        <span th:text="${page.totalElements}">0</span> results
    </div>
    <div id="hotelResults" th:fragment="hotelResults">
        <!-- Results table -->
    </div>
</section>
```

If only `hotelResults` is replaced, the counter area will stay unchanged. If page data also changes the total result count, request rendering both:

```xml
<render fragments="resultCount,hotelResults" />
```

Do not request rendering both a parent fragment and a child fragment at the same time if the client replaces the parent first and removes the child target from the DOM. Choose non-overlapping regions or render only the parent fragment.

## 6. Configuring Thymeleaf for Spring Web Flow

When using Spring Framework 6, Thymeleaf integration requires Spring Web Flow 3.0 or newer. For Spring Framework 5, Thymeleaf docs specify Spring Web Flow 2.5. Use the Thymeleaf artifact matching your Spring line:

| Spring platform | Thymeleaf integration | Spring Web Flow |
| --- | --- | --- |
| Spring Framework 5.x | `thymeleaf-spring5` | Compatible 2.5 line |
| Spring Framework 6.x | `thymeleaf-spring6` | 3.0 and above |

Do not mix `spring5` and `spring6` package classes in the same configuration. The examples below use Spring 6 and Thymeleaf Spring 6.

### 6.1. Registering AjaxThymeleafViewResolver

Instead of the default `ThymeleafViewResolver`, Web Flow integration uses the Ajax-aware resolver:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.ViewResolver;
import org.thymeleaf.spring6.SpringTemplateEngine;
import org.thymeleaf.spring6.webflow.view.AjaxThymeleafViewResolver;
import org.thymeleaf.spring6.webflow.view.FlowAjaxThymeleafView;

@Configuration
public class ThymeleafWebFlowViewConfiguration {

    @Bean
    public ViewResolver thymeleafViewResolver(
            SpringTemplateEngine templateEngine) {

        AjaxThymeleafViewResolver resolver =
                new AjaxThymeleafViewResolver();
        resolver.setViewClass(FlowAjaxThymeleafView.class);
        resolver.setTemplateEngine(templateEngine);
        return resolver;
    }
}
```

`AjaxThymeleafViewResolver` handles Ajax integration at the resolver layer; `FlowAjaxThymeleafView` is the view dedicated to Spring Web Flow for resolving and rendering fragments requested by the flow.

### 6.2. Wiring the Resolver into MvcViewFactoryCreator

The flow must use that resolver when creating views:

```java
import java.util.Collections;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.engine.builder.ViewFactoryCreator;
import org.springframework.webflow.mvc.builder.MvcViewFactoryCreator;
import org.springframework.web.servlet.ViewResolver;

@Configuration
public class WebFlowViewFactoryConfiguration
        extends AbstractFlowConfiguration {

    @Bean
    public ViewFactoryCreator viewFactoryCreator(
            ViewResolver thymeleafViewResolver) {

        MvcViewFactoryCreator creator = new MvcViewFactoryCreator();
        creator.setViewResolvers(
                Collections.singletonList(thymeleafViewResolver));
        creator.setUseSpringBeanBinding(true);
        return creator;
    }

    @Bean
    public FlowBuilderServices flowBuilderServices(
            ViewFactoryCreator viewFactoryCreator) {

        return getFlowBuilderServicesBuilder()
                .setViewFactoryCreator(viewFactoryCreator)
                .build();
    }
}
```

This is the view-factory portion of configuration. The application still needs to register the flow registry, flow executor, handler mapping/adapter, and service beans per standard Spring Web Flow setup. Do not create two separate `ViewFactoryCreator` beans and accidentally leave the flow registry using a default creator.

### 6.3. How Does a Regular Resolver Differ from an Ajax Resolver?

| Resolver | View created | Behavior |
| --- | --- | --- |
| `ThymeleafViewResolver` | `ThymeleafView` | Renders template by view name |
| `AjaxThymeleafViewResolver` + `FlowAjaxThymeleafView` | Web Flow Ajax-compatible view | Recognizes Ajax and renders fragments specified by Web Flow |

Having `th:fragment` in the template is insufficient if the resolver still instantiates views that do not know how to extract fragments requested by Web Flow.

## 7. Tiles: Using Attributes as Fragments

In Spring MVC applications using JSP, Tiles can structure a page into separate attributes. Combined with Spring Web Flow's Ajax-aware resolver/view, each attribute can be rendered independently.

### 7.1. Tiles Definition

```xml
<definition name="hotels/index" extends="standardLayout">
    <put-attribute name="body" value="hotels/indexBody" />
</definition>

<definition name="hotels/indexBody"
            template="/WEB-INF/hotels/index.jsp">
    <put-attribute name="hotelSearchForm"
                   value="/WEB-INF/hotels/hotelSearchForm.jsp" />
    <put-attribute name="bookingsTable"
                   value="/WEB-INF/hotels/bookingsTable.jsp" />
</definition>
```

In this example, `hotelSearchForm` and `bookingsTable` are attributes that can be specified as fragments. The main view still renders the full layout and body on standard requests.

### 7.2. Using a Resolver/View Supporting Tiles Fragments

Per the Spring Web Flow 3.0 Reference:

```xml
<bean id="tilesViewResolver"
      class="org.springframework.webflow.mvc.view.AjaxUrlBasedViewResolver">
    <property name="viewClass"
              value="org.springframework.webflow.mvc.view.FlowAjaxTiles3View" />
</bean>
```

The resolver detects Ajax requests and creates a compatible view to render the corresponding attributes. Example transition in the flow:

```xml
<view-state id="reviewBookings" view="hotels/index">
    <transition on="refreshBookings">
        <evaluate expression="bookingService.refreshBookings()" />
        <render fragments="bookingsTable" />
    </transition>
</view-state>
```

Here the fragment name `bookingsTable` must match an attribute in the Tiles definition. It is neither a JSP filename nor a state ID.

### 7.3. When to Choose Tiles?

Tiles fits when an application already uses a layout/attribute structure and wants to keep using JSP for UI sections. If a new project already uses Thymeleaf, there is no need to introduce Tiles just for partial rendering; configure the corresponding Thymeleaf Web Flow integration instead.

## 8. Plain JSP Does Not Have a Built-In Fragment Renderer

A configuration like:

```xml
<bean class="org.springframework.web.servlet.view.InternalResourceViewResolver">
    <property name="prefix" value="/WEB-INF/jsp/" />
    <property name="suffix" value=".jsp" />
</bean>
```

normally creates `InternalResourceView`/`JstlView` to forward to a JSP and render the entire page. It has no built-in contract to receive `hotelResults` and extract only one section of a JSP.

That does not mean JSP cannot participate in partial rendering. You can:

- Use JSPs as templates for Tiles and expose Tiles attributes as fragments.
- Use a custom view/renderer that knows how to render individual JSP parts.
- Move the UI regions requiring partial updates to a template engine with proper fragment integration.

What matters is **whether the view used by Web Flow can render fragments individually**, not the `.jsp`, `.html`, or `.xhtml` file extension.

## 9. JSF Has Its Own Ajax Model

Spring Web Flow integrates with JSF via the component tree. For JSF, Web Flow 3.0 requires JSF 4.0 or newer; configuration uses `JsfFlowHandlerAdapter` and `JsfAjaxHandler` instead of Spring JavaScript's default Ajax handler.

Adapter configuration example:

```xml
<bean class="org.springframework.faces.webflow.JsfFlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
```

JSF components can specify render targets using JSF's Ajax mechanism:

```xml
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html"
      xmlns:f="jakarta.faces.core">
<h:form id="hotelSearch">
    <h:commandLink id="nextPage"
                   value="Next Page"
                   action="nextPage">
        <f:ajax execute="@this" render="hotelResults" />
    </h:commandLink>

    <h:panelGroup id="hotelResults" layout="block">
        <h:dataTable value="#{hotels}" var="hotel">
            <h:column>
                <h:outputText value="#{hotel.name}" />
            </h:column>
        </h:dataTable>
    </h:panelGroup>
</h:form>
</html>
```

Here `f:ajax` and component IDs drive JSF's partial lifecycle/rendering. Do not apply an `AjaxThymeleafViewResolver` configuration to JSF; each view technology has its own integration path.

## 10. Ajax Client and AjaxHandler

Spring Web Flow can detect Ajax via `AjaxHandler`. By default, Spring JavaScript configuration uses a handler compatible with Spring JS. If an application uses another Ajax library, you may need to supply a custom handler to `FlowHandlerAdapter` or `FlowController`.

A form emitting the `nextPage` event can use a button:

```html
<form id="searchForm" method="post" action="">
    <button id="nextPage"
            type="submit"
            name="_eventId_nextPage">
        Next Page
    </button>
</form>
```

With Spring JavaScript, you can decorate the button to send an Ajax request:

```html
<script src="/resources/dojo/dojo.js"></script>
<script src="/resources/spring/Spring.js"></script>
<script src="/resources/spring/Spring-Dojo.js"></script>

<script>
    Spring.addDecoration(
        new Spring.AjaxEventDecoration({
            formId: "searchForm",
            elementId: "nextPage",
            event: "onclick"
        })
    );
</script>
```

The resource URLs are examples; appropriate resource handler/servlet mappings must be configured. With other libraries, send events to the flow execution URL and use a compatible `AjaxHandler`. Sending a request via fetch alone does not guarantee Spring Web Flow recognizes the response as a fragment update.

### 10.1. Who Decides Which Fragments Are Returned?

When the flow definition declares:

```xml
<render fragments="hotelResults" />
```

the server knows which fragments to return from the flow definition. This decouples fragment selection from client code. With a plain Spring MVC controller, the client might have to pass a fragment parameter so the resolver knows what to render; that is a different integration pattern.

### 10.2. AjaxHandler Does Not Replace the View

`AjaxHandler` helps detect Ajax requests and adjust certain behaviors such as redirects. It does not parse templates or extract arbitrary HTML. Fragment rendering still requires a corresponding view implementation.

## 11. Integration Example: Paginating Hotel Results

Problem: the `reviewHotels` screen displays a hotel list and a Next Page button. When clicked, the flow increments the page, loads new data, and swaps only `hotelResults`.

### 11.1. Flow Definition

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">

    <var name="searchCriteria"
         class="com.example.hotel.SearchCriteria" />

    <on-start>
        <set name="searchCriteria.page" value="0" />
        <set name="searchCriteria.pageSize" value="10" />
    </on-start>

    <view-state id="reviewHotels" view="hotels/review">
        <on-render>
            <evaluate expression="hotelService.findPage(searchCriteria)"
                      result="viewScope.hotelPage" />
        </on-render>

        <transition on="nextPage">
            <evaluate expression="searchCriteria.nextPage()" />
            <render fragments="hotelResults,resultCount" />
        </transition>

        <transition on="previousPage">
            <evaluate expression="searchCriteria.previousPage()" />
            <render fragments="hotelResults,resultCount" />
        </transition>
    </view-state>
</flow>
```

The `nextPage` and `previousPage` events omit `to`, so the flow remains in `reviewHotels`. After the action updates criteria, the view re-renders the requested fragment list. `on-render` loads the new page of results into `viewScope.hotelPage`.

### 11.2. Thymeleaf Template

```html
<main xmlns:th="http://www.thymeleaf.org">
    <h1>Hotels</h1>

    <div id="resultCount" th:fragment="resultCount">
        <span th:text="${hotelPage.totalElements}">0</span>
        results
    </div>

    <section id="hotelResults" th:fragment="hotelResults">
        <article th:each="hotel : ${hotelPage.content}">
            <h2 th:text="${hotel.name}">Hotel Name</h2>
            <p th:text="${hotel.city}">City</p>
        </article>
    </section>

    <form id="searchForm" method="post" action="">
        <button type="submit"
                id="previousPage"
                name="_eventId_previousPage">
            Previous Page
        </button>
        <button type="submit"
                id="nextPage"
                name="_eventId_nextPage">
            Next Page
        </button>
    </form>
</main>
```

The template has two fragment names and two matching DOM IDs. When the flow requests `hotelResults,resultCount`, the view must render both regions from the same updated model.

### 11.3. Behavior Without Ajax

A view-state transition can still behave as a normal request if the client does not send Ajax decoration. In that case, the view may render the full page depending on configuration and view implementation. This keeps the baseline experience working even when JavaScript is unavailable or disabled, as long as the form submits the right event.

## 12. When Should Fragment Rendering Be Avoided?

Partial rendering is useful when updated regions are small and independent. However, not every action is a good fit:

- If an event transitions to a new state, rendering the new view or redirecting is usually better than updating old fragments.
- If the entire page layout changes, reloading the page may be simpler and easier to keep synchronized.
- If a fragment depends on too many other regions, updating many fragments easily leads to inconsistent DOM state.
- If the client is an SPA that expects JSON and renders components itself, there is no need to return HTML fragments; design an appropriate JSON endpoint/API or integration instead.
- If the view cannot render sections independently, do not merely add `<render>` and expect the framework to slice HTML automatically.

## 13. Common Errors and Diagnostics

| Symptom | Common cause | How to check |
| --- | --- | --- |
| Server returns full HTML page | Resolver creates a regular view instead of an Ajax-aware view | Check resolver type and view class |
| Fragment returns empty | Name in `fragments` does not match fragment/attribute name | Compare flow XML with template/Tiles definition |
| Browser does not update content | Fragment lacks DOM ID or ID mismatch | Inspect HTML response and current DOM |
| Ajax request causes full-page redirect | `AjaxHandler` does not recognize the client/library | Check handler and request markers |
| Flow does not update page | Wrong event parameter or wrong execution key | Inspect Network request, `_eventId_*`, and flow execution URL |
| View renders fragments in MVC but not in Web Flow | Flow view factory uses a different resolver | Inspect `MvcViewFactoryCreator` |
| Thymeleaf has fragments yet returns full template | Using `ThymeleafViewResolver` instead of Web Flow Ajax resolver | Register `AjaxThymeleafViewResolver` + `FlowAjaxThymeleafView` |
| JSP fails to extract region | Plain JSP view has no fragment contract | Use Tiles/custom view or a supporting technology |
| Tiles fragment not found | Fragment name is not a Tiles attribute | Inspect Tiles definition |
| Nested fragments update incorrectly | Rendering parent and child simultaneously or duplicate IDs | Choose non-overlapping, unique regions |
| Stale fragment data | Action did not update model or `on-render` did not run as expected | Check action order, render hook, and model |
| Ajax response contains error HTML | Validation/exception returned a different error view | Check message context, status/response, and server logs |

### 13.1. Ordered Diagnostic Procedure

1. **Request:** does the Network tab show the right flow URL, execution key, and event ID?
2. **Flow:** was the transition processed and is `<render>` in the right transition?
3. **Model:** did the action update data before the view rendered?
4. **View factory:** is the flow using the right view resolver?
5. **Fragment selector:** does the fragment name exist in the template or Tiles definition?
6. **Markup:** does the response contain the needed fragments and DOM IDs?
7. **Client:** did the Ajax handler receive the response and replace the right elements?

Selectively enable `DEBUG` logging for Spring Web Flow and view integration in development environments. Avoid logging full requests/form payloads if they contain personal data or tokens.

## 14. Testing Fragment Rendering

A test confirming that a transition ran is not enough to prove fragment rendering works. You need to test both the server response and client-side DOM.

### 14.1. Testing Flow Transitions

With `AbstractXmlFlowExecutionTests` or an equivalent flow integration test:

- Start the flow in `reviewHotels`.
- Send the `nextPage` event.
- Verify the flow stays in the same view-state.
- Verify the page criteria changed and the service was called with the new page.
- Verify the requested fragments match the view configuration.

Unit flow tests do not automatically verify whether the view resolver returns the right fragment HTML; that requires an integration test with the actual view technology.

### 14.2. Testing HTTP Responses

Send an Ajax request to the flow and verify:

1. The response does not contain the entire outer layout/document if the contract calls for fragments.
2. The response includes the `hotelResults` markup.
3. The response contains stable DOM IDs for the client to replace content.
4. The response does not contain fragments outside the requested list, except any wrapper mandated by the view implementation.
5. Validation/exception errors return an appropriate response for the client to show messages.

### 14.3. Browser Testing

In a browser integration test:

- Capture the table content before clicking Next.
- Click the button and wait for the Ajax response.
- Verify the URL/flow execution did not navigate unexpectedly.
- Verify DOM nodes stay intact or are replaced properly per the client strategy.
- Verify the results and counter changed.
- Check the console for JavaScript errors.

If using Spring JavaScript, verify JS resources loaded and decorations were registered. With another library, verify its fragment-handling callback.

## 15. Practice Exercise

An order management screen displays filters, a result counter, and an orders table. Configure Ajax to update only the table and counter regions when the user changes filters.

Requirements:

1. Create `view-state id="reviewOrders"` using the Thymeleaf template `orders/review`.
2. Declare the `applyFilters` event and call an action updating search criteria.
3. Use `<render fragments="orderCount,orderTable"/>`.
4. Create two Thymeleaf fragments with matching `th:fragment` names and DOM IDs.
5. Configure `AjaxThymeleafViewResolver` and `FlowAjaxThymeleafView`.
6. Wire the resolver into the `MvcViewFactoryCreator` used by the flow builder.
7. Trigger an Ajax request emitting the `applyFilters` event.
8. Write a flow test verifying state stays unchanged and HTTP/browser tests verifying only the two regions update.
9. Try removing `id` from one fragment and describe the client-side failure.
10. Try swapping the resolver back to the default `ThymeleafViewResolver` and explain why fragment rendering is no longer handled per the Web Flow contract.

**Self-check questions:**

- Why is `<render fragments="orderTable"/>` insufficient if the resolver lacks fragment support?
- Why does a Thymeleaf fragment need both `th:fragment` and `id` in Spring JavaScript integration?
- With Tiles, where do fragment names come from?
- Why cannot `AjaxHandler` split a JSP into HTML regions by itself?
- When using JSF, why should you use `JsfFlowHandlerAdapter` and component Ajax mechanisms instead of configuring a Thymeleaf resolver?

## 16. Pre-Enabling Partial Rendering Checklist

- [ ] The flow transition emits the right event and includes `<render fragments="..."/>`.
- [ ] The transition omits a target if the goal is to re-render the current view.
- [ ] Fragment names match definitions in the view technology.
- [ ] The view technology can render the selected parts in isolation.
- [ ] The view resolver creates the proper Ajax-aware view.
- [ ] The flow's `ViewFactoryCreator` uses that resolver.
- [ ] `AjaxHandler` recognizes the client's requests.
- [ ] Fragments have stable DOM IDs for client replacement.
- [ ] Overlapping DOM regions are not rendered together unintentionally.
- [ ] The model is updated before fragments are rendered.
- [ ] Tests cover server responses and browser DOM, not only flow transitions.
- [ ] A fallback path or full-page behavior works when JavaScript is unavailable.

## 17. Key Takeaways

- Partial rendering requires a view technology capable of splitting a page into referencable parts and rendering them independently.
- `<render>` only declares which fragments the flow wants updated; it does not grant fragment rendering capability to arbitrary views.
- With Thymeleaf + Spring 6, use Spring Web Flow 3.0+ and `thymeleaf-spring6` integration; configure `AjaxThymeleafViewResolver` with `FlowAjaxThymeleafView`.
- Wire the resolver into the `MvcViewFactoryCreator` used by the flow builder; configuring only a regular MVC resolver may leave the flow rendering full pages.
- With Thymeleaf, `th:fragment` names the fragment and `id` tells the client which DOM region to replace. DOM selectors can also be used instead of `th:fragment`.
- With Tiles, fragments correspond to attributes in Tiles definitions and require Web Flow's Ajax-aware view resolver/view.
- Plain JSP has no built-in fragment extraction mechanism; use JSP with Tiles or a custom view instead.
- JSF uses the component tree and `JsfAjaxHandler`/`JsfFlowHandlerAdapter`; view configuration must follow JSF integration.
- Testing must cover the request, fragment response, and actual DOM update.

### References

- [Spring Web Flow 3.0.0 Reference Guide — Rendering Fragments](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html#_rendering_fragments)
- [Spring Web Flow 3.0.0 Reference Guide — Handling Ajax Requests](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html#_handling_ajax_requests)
- [Thymeleaf + Spring Tutorial 3.1 — Spring WebFlow integration and AJAX fragments](https://www.thymeleaf.org/doc/tutorials/3.1/thymeleafspring.html#spring-webflow-integration)
- [Thymeleaf Spring 6 API — FlowAjaxThymeleafView](https://www.thymeleaf.org/apidocs/thymeleaf-spring6/3.1.3.RELEASE/org/thymeleaf/spring6/webflow/view/FlowAjaxThymeleafView.html)
- [Spring Framework Reference — View Technologies](https://docs.spring.io/spring/reference/web/webmvc-view.html)
