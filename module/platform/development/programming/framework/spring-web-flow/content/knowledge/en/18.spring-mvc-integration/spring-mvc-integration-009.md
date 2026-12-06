# Flow-Relative Views and Shared ViewResolvers

## 1. Role of Views in Spring Web Flow and Spring MVC

In Spring Web Flow, a `view-state` describes a screen the user interacts with. The state's `view` attribute identifies the view name to display. The flow handles events, runs transitions, and decides the next `view-state`; Spring MVC resolves the view name to an actual UI resource and renders the HTTP response.

Two sides must work together:

- **Spring Web Flow** manages states, events, flow data, and when to display a view.
- **Spring MVC ViewResolver** translates a logical view name into a concrete `View` object, such as a JSP, Thymeleaf template, or another supported view type.

For example, a booking flow can declare:

~~~xml
<view-state id="enterDetails" view="booking/enterDetails">
    <transition on="continue" to="review"/>
</view-state>
~~~

The name `booking/enterDetails` is a logical view name. It is not necessarily a disk file path. A `ViewResolver` can translate it to `/WEB-INF/views/booking/enterDetails.jsp`, or to a corresponding template if the application uses Thymeleaf.

This lesson belongs to the **Spring MVC Integration** chapter of the **SPRING_WEB_FLOW** module. When modeling multi-step journeys with states, events, transitions, and subflows, organizing view names by flow and sharing view resolution keeps the UI consistent, minimizes duplicate configuration, and simplifies testing.

## 2. Logical View Names vs. Physical View Paths

Do not confuse these three values:

| Element | Example | Meaning |
| --- | --- | --- |
| View-state ID | `enterDetails` | State identifier inside the flow definition |
| Logical view name | `booking/enterDetails` | Name requested by the flow for display |
| Physical view path | `/WEB-INF/views/booking/enterDetails.jsp` | Template resource chosen by the resolver |

The view-state ID is used for flow navigation. The logical view name is used for view resolution. The physical path depends on the view technology and resolver configuration.

For example, an `InternalResourceViewResolver` can be configured as:

~~~xml
<bean id="jspViewResolver"
      class="org.springframework.web.servlet.view.InternalResourceViewResolver">
    <property name="prefix" value="/WEB-INF/views/"/>
    <property name="suffix" value=".jsp"/>
</bean>
~~~

With this configuration, logical name `booking/enterDetails` is combined with prefix and suffix to form `/WEB-INF/views/booking/enterDetails.jsp`.

If switching the UI to Thymeleaf, the application can swap the resolver for `ThymeleafViewResolver` and configure the templates accordingly. The flow can keep stable logical names if the view naming convention stays consistent.

This is the benefit of logical view names: flows do not depend directly on file extensions or template deployment paths.

## 3. Organizing Views Relative to Flows

### 3.1. Grouping Views by Flow Feature

When an application has multiple journeys, organize views by business feature or flow to prevent name collisions and help developers find templates quickly.

Example:

~~~text
/WEB-INF/views/
    booking/
        enterDetails.jsp
        selectRoom.jsp
        review.jsp
        completed.jsp
    checkout/
        shipping.jsp
        payment.jsp
        confirmation.jsp
    account/
        editProfile.jsp
        profileUpdated.jsp
    common/
        flowError.jsp
        sessionExpired.jsp
~~~

The booking flow references views in the `booking` group; the checkout flow uses `checkout`. This naming convention keeps views organized relative to each flow's feature while sharing a single application view root.

Example inside the booking flow:

~~~xml
<view-state id="enterDetails" view="booking/enterDetails">
    <transition on="next" to="selectRoom"/>
</view-state>

<view-state id="selectRoom" view="booking/selectRoom">
    <transition on="back" to="enterDetails"/>
    <transition on="next" to="review"/>
</view-state>

<view-state id="review" view="booking/review">
    <transition on="confirm" to="completed"/>
</view-state>

<end-state id="completed"/>
~~~

Here, `booking/enterDetails`, `booking/selectRoom`, and `booking/review` are logical names sharing the `booking/` prefix. They form a recognizable group and avoid colliding with views from other flows.

### 3.2. Flow-Relative Names and Resolution Conventions

Some application setups use the concept of a **flow-relative view name**: a view name interpreted in the context of the currently running flow. For example, a flow might declare the short name `enterDetails`, while the resolution mechanism locates the view group belonging to that flow.

The key point is that this behavior depends on the `ViewFactoryCreator`, resolvers, and naming conventions configured by the application. Do not assume every short name is automatically joined with the flow definition's directory. If you want relative names, define the mapping rule clearly and test the resolved output.

A simple, predictable convention is to include the feature namespace directly in the flow XML:

~~~xml
<view-state id="enterDetails" view="booking/enterDetails"/>
~~~

When you want a resolver to prepend a flow-based prefix automatically, configure the corresponding flow-relative mechanism and document the mapping in the project. Avoid adding the prefix both in XML and in the resolver, which can turn into `booking/booking/enterDetails`.

### 3.3. Avoid Physical Paths as View Names Unless Necessary

The following ties the flow to a specific deployment location:

~~~xml
<view-state id="enterDetails"
            view="/WEB-INF/views/booking/enterDetails.jsp"/>
~~~

This may work under some view setups, but it couples the flow to a specific view technology and file layout. If you later migrate from JSP to Thymeleaf or move template directories, you must edit many flow definitions.

Logical names are usually far more flexible:

~~~xml
<view-state id="enterDetails" view="booking/enterDetails"/>
~~~

Use physical paths only when the application has a clear reason and an agreed convention for how resolvers process them.

## 4. Sharing ViewResolvers Between Spring MVC and Spring Web Flow

### 4.1. Why Share Resolvers?

In a Spring MVC application containing both regular controllers and flows, both request paths need to render views. If each configures an independent resolver, subtle discrepancies arise:

- Controllers look up templates in one directory while flows look in another.
- A logical name resolves to a JSP in MVC but fails in a flow.
- Prefix, suffix, locale, or theme rules diverge.
- The same view gets configured twice with inconsistent behavior.

Sharing a `ViewResolver` or a consistent resolver list lets Spring MVC and Spring Web Flow understand the exact same logical view names. With Spring Web Flow MVC, `MvcViewFactoryCreator` accepts the resolver list to build views for `view-state` steps.

### 4.2. Illustrative XML Configuration

The example below uses JSP and one shared resolver:

~~~xml
<bean id="jspViewResolver"
      class="org.springframework.web.servlet.view.InternalResourceViewResolver">
    <property name="prefix" value="/WEB-INF/views/"/>
    <property name="suffix" value=".jsp"/>
</bean>

<bean id="mvcViewFactoryCreator"
      class="org.springframework.webflow.mvc.builder.MvcViewFactoryCreator">
    <property name="viewResolvers">
        <list>
            <ref bean="jspViewResolver"/>
        </list>
    </property>
</bean>

<webflow:flow-builder-services
        id="flowBuilderServices"
        view-factory-creator="mvcViewFactoryCreator"/>
~~~

The `webflow` namespace declaration must be present in the configuration file. The flow registry and flow executor must also be configured per your deployment architecture.

In Spring MVC, `DispatcherServlet` uses the `ViewResolver` beans registered in its `WebApplicationContext`. Web Flow's `MvcViewFactoryCreator` also references `jspViewResolver`. Hence, both controllers and flows resolve `booking/review` using the exact same prefix and suffix.

When using multiple resolvers, the list in `MvcViewFactoryCreator` must reflect your application's priority order. Specialized resolvers normally go before general-purpose ones. `InternalResourceViewResolver` should usually be last because it constructs views for many names even if the JSP file does not exist; placing it too early can shadow other template resolvers.

### 4.3. Bean Registration Location and Context Hierarchy

Ensure `ViewResolver` and `MvcViewFactoryCreator` reside in contexts visible to one another.

In a Spring MVC setup with a root context and a `DispatcherServlet` child context:

- The root context normally holds shared services and repositories.
- The child context normally holds controllers, MVC configuration, view resolvers, and servlet Web Flow integration beans.
- The child context can see beans in the root context.
- The root context cannot automatically see beans declared solely in a child context.

A common organization puts view resolvers and Web Flow MVC configuration in the `DispatcherServlet` context handling flow requests. If `MvcViewFactoryCreator` lives in another context, verify explicitly that resolver beans can be injected and are picked up in the right place.

Avoid declaring two resolver beans with the same logical name but different prefixes/suffixes across root and child contexts. Bean shadowing or picking the wrong instance can cause controllers and flows to render different results.

## 5. Integrating with FlowHandlerMapping and FlowHandlerAdapter

To route Spring MVC requests to flows, applications typically configure `FlowHandlerMapping` and `FlowHandlerAdapter`.

Simplified configuration example:

~~~xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry"/>
    <property name="order" value="1"/>
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor"/>
</bean>
~~~

`FlowHandlerMapping` finds the flow matching the request using the registry and mapping rules. `FlowHandlerAdapter` passes the request to `FlowExecutor` to start or resume the flow execution.

These two components handle request routing and flow execution. `MvcViewFactoryCreator` together with the `ViewResolver` list handles creating views for view-states. These are related but distinct responsibilities:

| Component | Responsibility |
| --- | --- |
| `FlowHandlerMapping` | Determines which flow owns the request |
| `FlowHandlerAdapter` | Dispatches the request to the flow executor |
| `FlowExecutor` | Starts, resumes, and terminates flow executions |
| `MvcViewFactoryCreator` | Creates the view factory for view-states |
| `ViewResolver` | Resolves logical view names into `View` objects |

A flow setup can transition to the right state and still fail to render if the resolver cannot locate the template. Conversely, the presence of a template does not mean requests are routed to the right flow.

## 6. Complete Example of View Naming Conventions

Suppose an application registers a `booking` flow from the reservation feature's flow resources. Views are stored under `/WEB-INF/views/booking/`. The JSP resolver uses prefix `/WEB-INF/views/` and suffix `.jsp`.

Flow XML:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">

    <view-state id="enterDetails" view="booking/enterDetails">
        <transition on="continue" to="review"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="edit" to="enterDetails"/>
        <transition on="confirm" to="complete"/>
    </view-state>

    <end-state id="complete"/>
</flow>
~~~

View mapping:

| Logical view name | Path generated by ViewResolver |
| --- | --- |
| `booking/enterDetails` | `/WEB-INF/views/booking/enterDetails.jsp` |
| `booking/review` | `/WEB-INF/views/booking/review.jsp` |

A regular controller can return the same logical convention:

~~~java
@Controller
public class BookingHelpController {

    @GetMapping("/booking/help")
    public String help() {
        return "booking/help";
    }
}
~~~

With the shared resolver, the controller renders `/WEB-INF/views/booking/help.jsp`, while the flow renders `enterDetails` and `review` under the same rules. Sharing logical naming lets the development team follow one consistent convention whether a view is opened from a controller or from a flow.

## 7. Resolver Chain, Priority Order, and Overlapping View Names

An application may use multiple view types—for example, Thymeleaf for HTML pages, PDF views for documents, and JSP for legacy screens. In that setup, the resolver chain needs a clear order.

Example ordering principles:

1. Specialized resolvers for specific view types or namespaces.
2. Primary template resolver for the application.
3. General-purpose or fallback resolvers.
4. Any resolver capable of matching almost any view name goes last if it could shadow other resolvers.

View names should carry feature namespaces, such as `booking/review`, `account/profile`, or `common/error`. Avoid generic names like `success`, `form`, or `detail` across directories without clear conventions.

If two resolvers can both resolve the same name, the result depends on order and how a resolver behaves on missing views. Therefore, tests must confirm which resolver is chosen for every major view group.

## 8. Locale, Theme, and Rendering Attributes

Spring MVC can use locale resolvers, theme resolvers, and components supporting content rendering. When flows share the same view resolution mechanism, verify views render in the right request context so attributes like locale, theme, and model apply as expected.

Keep these points in mind:

- Validation messages should use message codes and a message source instead of hardcoding strings inside flows.
- Logical view names should never embed user info or request data.
- Data needed for rendering must be placed into the appropriate `view-state` model.
- Shared error or expired-session views should be clearly organized with safe navigation paths.
- Never put sensitive data into the model merely for display convenience.

If flows run under multiple `DispatcherServlet` instances, each servlet may have its own context and resolvers. Verify which servlet handles the flow and which view resolver actually serves that request.

## 9. Common Issues and Investigation

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Flow enters `view-state` but reports view not found | Logical name mismatches resolver or template missing | Check `view` in flow, prefix/suffix, and template path |
| Controller renders same name but flow cannot | `MvcViewFactoryCreator` is not using MVC's resolver or uses a different list | Check `viewResolvers` property and bean context |
| Flow looks in the wrong view directory | Flow-relative prefix missing or prepended twice | Check naming convention and relative resolution config |
| JSP chosen instead of Thymeleaf | JSP resolver appears first and accepts broad names | Reorder resolvers; place catch-all resolver last |
| Flow A's view collides with Flow B | Generic unnamespaced view names | Use grouped names like `booking/...` and `checkout/...` |
| Resolver bean not injected | Bean lives in a context invisible to Web Flow config | Check root/child context and bean registration location |
| Flow request never reaches `FlowHandlerAdapter` | Mapping or handler order mismatch | Check flow URL, registry, and handler mapping order |

During investigation, record four items: request URL, flow ID/state ID, logical view name, and the actual resolver invoked. These four facts separate flow routing bugs from template resolution bugs.

## 10. Testing View Configuration

Tests should verify both the flow path and view resolution results.

### 10.1. Testing Resolvers Independently

- Invoke the resolver with logical name `booking/review`.
- Verify it produces the expected `View` type.
- Check the path or template applies the expected prefix/suffix.
- Verify non-existent names follow the application's fallback policy.

### 10.2. Spring MVC Integration Tests

- Send a request to a controller returning `booking/help`.
- Confirm `DispatcherServlet` uses the expected resolver.
- Send a request launching the flow and verify `view-state` renders under the same convention.
- Check resolver order when multiple template types exist.

### 10.3. Flow Execution Tests

- Launch the flow and confirm the first view resolves.
- Send an event to transition to the next `view-state` and verify the new logical view name is used.
- Verify backward transitions still render the expected template.
- Verify validation-error events keep the user on the `view-state` and show proper messages.
- Verify expired or errored flows can display an appropriate error view.

Include at least one test for a flow and one for a controller sharing the same logical view convention. This catches cases where two render paths accidentally use different resolvers.

## 11. Workflow for Organizing Views and Resolvers

When adding a new `view-state`, follow this sequence:

1. **Identify the owning flow.** Choose a feature namespace to avoid name clashes with other flows.
2. **Choose a logical view name.** Use a stable name like `booking/review`, omitting `.jsp` when the resolver picks templates.
3. **Create the template at the agreed location.** Check the resolver's prefix/suffix or template root.
4. **Register shared resolvers.** Ensure `DispatcherServlet` and `MvcViewFactoryCreator` share consistent configuration.
5. **Check flow-relative resolution if used.** Verify short names map once without duplicate prefixes.
6. **Verify context hierarchy.** Confirm resolver beans and the view factory see one another.
7. **Test both controllers and flows.** Render views under the same naming convention to ensure consistent output.

For the booking app, the flow uses `booking/enterDetails`, `booking/review`, and `booking/completed`; the help controller can return `booking/help`. The same resolver produces all corresponding views under the `booking` directory. The flow retains navigation responsibility; Spring MVC retains UI resolution and rendering responsibility.

## 12. Self-Check

- Is a view-state ID a JSP file path? No. It identifies a state inside the flow.
- What does the `view` attribute typically contain? A logical view name resolved by the view factory/resolver.
- What does `ViewResolver` do? Converts a logical name into a `View` object.
- Why share resolvers between MVC and Web Flow? So view names, prefixes/suffixes, and rendering rules stay consistent.
- Through which property does `MvcViewFactoryCreator` receive resolvers? `viewResolvers`.
- Does flow-relative view naming automatically behave identically in every app? No. You must inspect the configured resolver mechanism and conventions.
- If a controller renders a view but a flow cannot, what should you check? `MvcViewFactoryCreator`'s resolver list, the bean context, and the logical view name.
- Why should a general-purpose resolver usually be placed last? It can match too broadly and shadow specialized resolvers.

Organizing views by flow and sharing `ViewResolver` configuration lets Spring Web Flow integrate naturally with Spring MVC. When logical view names, resolver chains, and context hierarchy are clearly defined, screens in multi-step journeys become easier to organize, render consistently, and test cleanly.
