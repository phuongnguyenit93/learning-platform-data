# Evaluating Spring JavaScript, Dojo, and Tiles Integrations in Legacy Code

A legacy Spring Web Flow application may use Spring JavaScript to dispatch events via Ajax, Dojo to build widgets, and Tiles to compose layouts or render individual fragments. When upgrading, these layers are often coupled through contracts invisible from a dependency file alone.

This lesson belongs to the **Legacy Application Upgrade** chapter of the **SPRING_WEB_FLOW** module. Its goal is to accurately evaluate the UI and integration layers before replacing them, while preserving multi-step journeys modeled with states, events, transitions, subflows, binding, and validation.

## 1. Evaluation Goals and Scope

After this lesson, you will be able to:

- Distinguish the roles of Spring JavaScript, Dojo/Dijit, and Apache Tiles.
- Identify which code and assets are genuinely used by the application.
- Recognize Ajax contracts including requests, fragments, redirects, and widget initialization.
- Assess the impact of moving to Spring Framework 6/Jakarta on Tiles.
- Choose a strategy to temporarily retain, incrementally replace, or transition to full-page rendering.
- Design regression tests to prevent lost events, binding errors, or duplicated side effects.

This is an evaluation and upgrade-planning lesson. Legacy configuration snippets are shown to recognize old systems; they should not be taken as recommendations to reintroduce them into new applications.

## 2. Three Components Serving Three Different Roles

| Component | Typical Role in Legacy Applications | Identification Signals |
| --- | --- | --- |
| Spring JavaScript | Decoration, client-side validation, Ajax dispatch, and response handling | `Spring.js`, `Spring-Dojo.js`, `Spring.addDecoration(...)` |
| Dojo Toolkit/Dijit | Widgets, parsers, events, formatting, and UI interactions | `dojo`, `dijit`, `dojox`, `data-dojo-type`, themes like `tundra` |
| Apache Tiles | Server-side layout/template composition; may participate in fragment rendering | Tiles definitions, Tiles taglibs, configurers, and view resolvers |
| Spring Web Flow | Manages executions, states, events, scopes, and navigation | Flow XML, executor, registry, flow handler |

Spring JavaScript is not another name for Spring Web Flow. Dojo is not a flow navigation engine, and Tiles does not store execution state.

```mermaid
flowchart TD
    U[User action] --> SJ[Spring JavaScript decoration]
    SJ --> DJ[Dojo and Dijit]
    SJ --> HTTP[Request carrying event and execution key]
    HTTP --> MVC[Spring MVC and FlowHandlerAdapter]
    MVC --> WF[Flow execution]
    WF --> V[View resolver]
    V --> T[Tiles layout or fragment]
    T --> DOM[Client updates DOM and widgets]
```

This diagram illustrates one common legacy integration pattern. A specific application might use Dojo directly, avoid Ajax altogether, or use Tiles purely for layouts. Determine the real execution path before estimating scope.

## 3. Version Milestones to Read Correctly

| Milestone | Information Relevant to Evaluation |
| --- | --- |
| Spring Web Flow 2.4 | `Spring.js` and Spring JavaScript resources marked deprecated |
| Spring Web Flow 2.5 | `spring-js` module is no longer separate; related Java classes moved into `spring-webflow` packages, while `spring-js-resources` is optional |
| Spring Framework 6.0 | Tiles integration in Spring MVC removed; platform moves to Jakarta EE |
| Spring Web Flow 3.0 | Targets Spring Framework 6/Jakarta compatibility; `booking-mvc` sample migrated away from Tiles |

Sources for the first two milestones are [What's New in Spring Web Flow 2.5](https://docs.spring.io/spring-webflow/docs/2.5.0.RELEASE/reference/html/whatsnew.html). [Spring Framework 6.0 Release Notes](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-6.0-Release-Notes) confirm the removal of Tiles integration and the baseline shift. The [Spring Web Flow 3.0 Release Announcement](https://spring.io/blog/2023/07/13/spring-web-flow-3-0-0-released/) explains that the sample switched to Thymeleaf Layouts because Tiles had not moved to Jakarta EE.

Apache records that Tiles retired in December 2018 and completed its move to the Attic in November 2019 at [Apache Attic — Tiles](https://attic.apache.org/projects/tiles.html). Therefore, evaluate both compatibility and long-term maintainability instead of hunting for a newer JAR just to keep old configs untouched.

These milestones do not imply every class or JavaScript file disappeared in the exact same release. Cross-check the artifacts, packages, and APIs of your **selected target version**. An example still appearing in historical docs does not prove that integration works on a new runtime.

For Dojo, verify whether the application uses Dojo Toolkit 1.x, a custom build, or another branch. Do not drop in another library carrying the Dojo name and treat it as a compatible patch upgrade.

## 4. Inventory by Source, Config, Assets, and Execution Path

A dependency list alone is insufficient because libraries can be copied straight into the webapp, packaged inside JARs, or served from another host.

### 4.1. Clues to Search For

| Category | Keywords or Locations to Inspect |
| --- | --- |
| Dependencies | `spring-js`, `spring-js-resources`, `tiles`, internally bundled Dojo |
| JavaScript/JSP | `Spring.addDecoration`, `AjaxEventDecoration`, `ValidateAllDecoration`, `dojo.require`, `require`, `dijit` |
| Markup | `dojoType`, `data-dojo-type`, form/button IDs, and fragment regions |
| MVC config | View resolvers, view factory creators, Ajax handlers, resource mappings |
| Tiles | Definitions XML, layout inheritance, `put-attribute`, `tiles` taglibs |
| Flow XML | View IDs, `render fragments`, `popup`, related transitions and events |
| Resources | `Spring.js`, `Spring-Dojo.js`, Dojo builds, themes, localization bundles |

The following commands are examples to run inside the repository being upgraded:

```powershell
rg -n -g '*.jsp' -g '*.jspx' -g '*.html' -g '*.js' 'Spring\.addDecoration|AjaxEventDecoration|ValidateAllDecoration|Spring-Dojo|dijit|dojoType|data-dojo-type' src
rg -n -g '*.xml' -g '*.java' -g '*.gradle' -g '*.kts' 'spring-js|AjaxTiles|TilesConfigurer|tiles3|tiles-definitions|fragments=|popup=' .
rg --files -g '*Spring*.js' -g '*dojo*' -g '*tiles*.xml' -g '*tundra*'
```

Search hits are leads, not proof of active usage. Commented-out snippets, unreferenced vendor files, or disabled configs must be separated from live code paths.

Commands in this lesson illustrate inventory methods only; this lesson does not assume searches were run or a specific application of yours was analyzed.

### 4.2. Confirm at Runtime

Walk through a representative journey and record:

1. Which JavaScript/CSS files are actually loaded and their URLs.
2. Which widgets are instantiated, whether via the parser or manual decoration.
3. Which requests are normal form submits versus Ajax requests.
4. How events, form data, execution keys, and CSRF tokens are transmitted.
5. Whether responses are full pages, fragments, or navigation directives.
6. Which view configuration actually resolves each view name.

Inspect packaged artifacts too, not just the source tree. An old Dojo copy can end up inside the WAR from a build step or transitive dependency even if absent from the main JavaScript directory.

## 5. Reading Spring JavaScript as an Integration Contract

Illustrative legacy snippet:

```javascript
Spring.addDecoration(new Spring.ElementDecoration({
    elementId: 'guestName',
    widgetType: 'dijit.form.ValidationTextBox',
    widgetAttrs: { required: true }
}));

Spring.addDecoration(new Spring.AjaxEventDecoration({
    elementId: 'nextButton',
    event: 'onclick',
    formId: 'reservationForm',
    params: { _eventId: 'next', fragments: 'messages,body' }
}));
```

This snippet shows several things happening at once:

- Upgrading a DOM node into a widget with its own lifecycle.
- Attaching a handler to a button.
- Submitting form data and a flow event.
- Requesting response handling under the active fragment contract.

The [Spring JavaScript Quick Reference 2.5.x](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/spring-js.html) documents decorations and treats `spring-js-resources` as an optional legacy compatibility module. During evaluation, identify what behavior each decoration supplies so you know what breaks when removing it.

Do not replace the entire Ajax snippet with `fetch(form.action)` and assume equivalence. That default call might issue a GET, omit the body, omit the event, and fail to handle redirects/fragments under the old protocol.

Even when manually sending a POST, verify:

| Contract Part | What to Preserve or Intentionally Change |
| --- | --- |
| Event | `next`, `back`, `cancel`, `confirm` sent exactly once |
| Payload | Visible fields, hidden fields, and widget values serialized properly |
| Execution | URL/key belongs to the current screen and active execution |
| Validation | Client supports UX; server retains proper checks |
| Response | Distinguishes fragments from full pages, navigation, and errors |
| DOM lifecycle | Old widgets are torn down; new widgets initialize cleanly |

## 6. Evaluating Dojo/Dijit at the Behavioral Level

Legacy Dojo does more than style inputs. A widget can alter how values are read, formatted, stored in hidden fields, validated, and submitted.

The [Dojo Toolkit 1.10 Dijit Form Guide](https://dojotoolkit.org/reference-guide/1.10/dijit/form.html) covers form widgets, validation, and mapped form controls. This underscores the need to compare both displayed values and wire payloads when replacing widgets.

### Common Data-Mismatch Cases

| Legacy Widget/Behavior | Questions When Replacing |
| --- | --- |
| Date widget | Which date format is submitted? Does it depend on locale or timezone? |
| Number/currency widget | Do grouping separators or canonical values sent to the server change? |
| ComboBox/FilteringSelect | Does it submit the displayed label or the option's ID? Is free-form input allowed? |
| Checkbox/radio | How is the unchecked state represented in the request? |
| Form widget | Can submission be blocked? Are plain HTML fields included in the submitted values? |
| Validation widget | When do errors appear, where does focus move, and is the server called when invalid? |

For example, seeing `1.250.000` in the browser does not prove the server receives the right numeric value. After an upgrade, the browser might submit the formatted display string instead of the canonical value the old widget supplied.

### Lifecycle During Fragment Replacement

When a DOM region holding widgets is replaced with fresh HTML, verify:

1. Are old handlers and widgets destroyed?
2. Do newly inserted nodes reuse IDs still registered by existing widgets?
3. Do parsers/decorations run once or multiple times?
4. Does a single click fire both an Ajax request and a normal form submit?
5. Do focus management and error messages stay keyboard-accessible?

Symptoms like working only on the second click, duplicate IDs, firing two requests, or widgets vanishing after validation usually stem from client-side lifecycle bugs rather than flow transitions.

Do not upgrade a custom Dojo build and replace all decorations simultaneously without a tested representative flow. For customized vendor code, diff against the upstream release to uncover behaviors the app relies on.

## 7. Tiles Can Be Both a Layout Engine and a Fragment Engine

Illustrative legacy definition:

```xml
<definition name="reservation/review" extends="baseLayout">
    <put-attribute name="body"
                   value="/WEB-INF/jsp/reservation/review.jsp" />
    <put-attribute name="messages"
                   value="/WEB-INF/jsp/common/messages.jsp" />
</definition>
```

An app using Tiles purely for layouts may only need to replace header, body, and footer with another composition mechanism. An app using Tiles for Ajax also relies on a contract rendering attributes like `body` or `messages` individually.

Do not assume `fragments="messages"` means "find the DOM node with ID `messages` and return it." That name may be resolved by the view implementation via a Tiles attribute or a custom rule. Inspect real HTTP responses and renderer configuration.

In flow XML, you may see:

```xml
<view-state id="review" view="reservation/review" model="reservationForm">
    <transition on="refreshQuote">
        <evaluate expression="quoteService.refresh(reservationForm)" />
        <render fragments="messages,body" />
    </transition>
    <transition on="next" to="payment" />
</view-state>
```

This illustrates a legacy integration pattern. View names, services, and fragments are application-defined; `<render>` only expresses the rendering request, while execution depends on the view stack.

If you replace Tiles with another template system while ignoring fragments, full-page GETs may look fine while Ajax validation or quote-refresh requests return structurally broken responses.

### Items to Map Out

- Flow view ID → active view resolver → Tiles definition.
- Definition → parent layout → templates and attributes.
- Fragment requested by client/flow → returned HTML region.
- Preparers or custom code → model data injected during rendering.
- Locale, wildcard, and inheritance rules if used by the application.

Pay special attention to preparers with side effects. If a preparer mutates business data during rendering, Refresh or fragment rendering can re-trigger it; this is a hazard to fix and test separately.

## 8. Moving to Spring 6/Jakarta Crosses a Runtime Boundary

When targeting Spring Framework 6, losing Tiles integration is not just changing one class name in XML. Legacy Servlet integration classes may also depend on Java EE namespaces, whereas the new runtime uses Jakarta.

Do not add old Spring MVC JARs alongside new ones just to bring back `TilesConfigurer` or removed view classes. Doing so creates an inconsistent classpath and runtime errors elsewhere.

Changing `javax.servlet` to `jakarta.servlet` in application code also does not automatically convert all dependent libraries or taglibs. Evaluate dependencies, container, and view engine together as one compatible stack.

The Web Flow 3.0 announcement notes that its sample moved to Thymeleaf Layouts as a reference example. That does not force every app to adopt the same template engine; pick a solution that satisfies your system's actual layout, binding, messaging, and fragment requirements.

If targeting a different generation, read the release notes for that generation specifically. Do not treat the Web Flow 3.0 baseline as a guarantee for newer lines.

## 9. Three Approaches Based on Dependency Depth

| Approach | When It Fits | Work to Clarify |
| --- | --- | --- |
| Retain temporarily on current runtime | Cannot replace everything yet; time-boxed with an explicit plan | Freeze scope, inventory versions, test behavior, and define an exit path |
| Switch to full-page rendering first | Ajax is not essential for the step being migrated | Preserve events/keys/binding, swap layout, verify redirects and UX |
| Replace per widget/fragment | Must keep partial updates or long flows | Redefine request/response protocol and client lifecycle |

Temporary retention does not solve incompatibilities with a target runtime. If the target requires dropping Tiles, replace or isolate that layer behind a clearly designed deployment boundary.

Full-page rendering can be a helpful intermediate step for some screens because it reduces the number of contracts changing at once. However, features like modals, autocomplete, or instant updates may need separate replacements; evaluate user impact carefully.

Replacing views and JavaScript also does not force moving navigation logic from flows to controllers or rewriting everything into an SPA. States, events, scopes, and subflows can remain your journey model if they still fit the application.

## 10. Example: Reducing Ajax Dependency on One Screen

Suppose the `next` transition on an input screen does not require partial rendering. You can switch that button to a full-page submit first, backed by the newly configured view stack.

Illustrative JSP using the Spring form tag library:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form id="reservationForm"
           modelAttribute="reservationForm"
           method="post"
           action="${flowExecutionUrl}">
    <label for="guestName">Guest Name</label>
    <form:input id="guestName" path="guestName" />
    <form:errors path="guestName" />

    <button type="submit" name="_eventId_next" value="next">
        Continue
    </button>
    <button type="submit" name="_eventId_cancel" value="cancel">
        Cancel
    </button>
</form:form>
```

Accompanying conditions:

- The model matches the form of the active execution.
- `flowExecutionUrl` is rendered properly by the view engine and stays valid across redirects.
- The server has matching converters, validators, and bindings.
- The form complies with active CSRF and authentication rules.
- Legacy decorations on this form/button are removed to avoid firing both Ajax and standard form submission.
- The new layout renders the page and error messages when the server returns validation failures.

This lesson does not assume JSP is the required target. The example simply clarifies the HTML form contract; if you pick Thymeleaf, FreeMarker, or another engine, preserve the submitted values and resulting bindings.

After this change, flow XML can still use `next` and `cancel` transitions. Bind/validate behavior on cancel must be configured in the flow; swapping a button does not itself control whether validation runs.

## 11. If Keeping Ajax, Define the New Contract Explicitly

Before writing new client code, document it in a table:

| Component | Example Contract to Agree On |
| --- | --- |
| Request URL | Current execution URL, not a stale key from a global variable |
| Method and payload | URL-encoded POST form or multipart matching the form type |
| Event | Convention for sending `next`, `cancel`, `refreshQuote` |
| Request classification | Which header/parameter signals an Ajax request to the server |
| Success response | Structured fragment or page-navigation directive |
| Validation | Field errors, global messages, and preserved input values |
| Lost session or re-login | Screen/response handled cleanly by the client |
| Technical errors | Never inject a full error page into a form region as a valid fragment |

Do not assume a `fetch` request is recognized by a legacy Ajax handler simply because it originates from JavaScript. Nor should you assume a new client understands custom redirect headers or conventions that legacy Spring JavaScript used to handle.

A redirect silently followed by an HTTP client will not necessarily update the browser's address bar. If following the redirect yields a login page, the client could accidentally inject that login page into a fragment. Write dedicated tests for session expiration and lost authentication.

If the entire form is replaced, its URL/key and tokens must update together. If only a message area is replaced while the server issued a new execution snapshot key, the rest of the form must still carry up-to-date state to continue. Do not just verify that the message box looks right.

View implementations and Ajax handlers vary across versions. Check the APIs/implementations of your target version; avoid copying class names verbatim from historical Tiles guides.

## 12. Static Assets and Caching Are Also Part of the Upgrade

When removing a resource JAR, audit every asset source:

- JS/CSS paths in layouts and JSP includes.
- Resource mappings and legacy servlets serving assets from the classpath.
- Custom Dojo builds, extra modules, and localization bundles.
- Themes, fonts, background images, and CSS rules targeting legacy widget DOM structures.
- CDNs, reverse proxies, or browser caches holding old bundles.

Do not treat HTTP `200` on a `.js` URL as proof that valid JavaScript was returned: misconfiguration can return a login page or HTML fallback. Check `Content-Type`, response body, and console parser errors.

A screen running new JavaScript while layout/cache still loads the legacy adapter can register handlers twice. Use versioned or fingerprinted assets per your build strategy so files travel together, then test upgrading from a tab opened prior to deployment.

If rolling back the UI, verify whether the new server still understands requests from the old bundle. Bundle updates and Ajax protocol changes require a clear compatibility or version-transition plan.

## 13. Contract-Driven Regression Testing

Flow definition tests remain essential, yet they cannot see Dojo parser failures, malformed fragments, or duplicate handler submissions. Combine engine, MVC, and browser tests.

| Category | Scenarios to Include | Key Assertions |
| --- | --- | --- |
| Standard form | Valid input then `next` | Right event, right model, right next state |
| Validation | Missing required field or bad format | Server stays on the right step; errors and user inputs render |
| Dates/numbers/locales | Formats supported by the app | Bound values carry accurate meaning, not just display text |
| Events | Next, in-flow Back, Cancel, Confirm | Each action sends the right event and expected request count |
| Fragments | Update quote/messages multiple times | No duplicate widgets/IDs; form remains submittable |
| Navigation | Ajax leads to a different state/view | URL/key and UI follow the new contract |
| Session | Session expires while form is open | Client reaches the proper recovery/login screen |
| Back/Refresh | Navigate back or reload after submit | No unintended data loss; no duplicate write commands |
| Multiple tabs | Two executions in one session | Keys and form state never leak across tabs |
| Completion | Flow returns outcome/output | Expected result and final redirect |

### Checking Side Effects

One click firing two HTTP requests might not create two orders in a tiny test fixture, yet it remains a bug to fix. Conversely, seeing a single HTTP request does not prove payments were not retried internally.

Use business stubs/probes tied to test-specific identifiers to assert the count of persisted outcomes. For final journey steps, verify both flow outcomes/outputs and persisted records per each layer's responsibility.

### Checking Usability

After replacing widgets, test keyboard navigation, validation focus management, labels, error messages, and target devices. Visual screenshot diffs only catch surface differences; they do not prove the form submits proper values or users can finish the journey.

## 14. Execution Roadmap on a Representative Journey

### Phase 1: Map the Current State

Pick a flow with input entry, validation, at least one fragment update, and an end state. Record actual dependencies, loaded assets, view resolvers, Tiles definitions, and request/response traces for each step.

The deliverable should be a dependency map and contract table, not just a list of JARs.

### Phase 2: Capture Pre-Change Behavioral Evidence

Establish engine tests for transitions/outcomes and browser tests for forms, fragments, and lost sessions. Tests should capture desired product behavior; avoid coupling assertions to legacy DOM structures slated for replacement.

### Phase 3: Separate Responsibilities

Move business side effects out of rendering or preparers if misplaced there. Clarify server-side validation, event mappings, and scope data. This lets you replace client/view layers within clean test boundaries.

### Phase 4: Replace an Evaluable Slice

Depending on system modularity, replace layouts first or convert one screen to full-page submits first. If moving to Spring 6, the updated rendering path must no longer rely on removed Tiles integrations.

### Phase 5: Replace Widgets or the Ajax Protocol

Migrate input types and interactions incrementally, checking real payloads after each batch. When dropping the old adapter, ensure the new client handles navigation, validation, and expired sessions per contract.

### Phase 6: Clean Up Leftovers and Operate

Delete legacy dependencies/assets only after confirming no live paths depend on them. Check packaged artifacts, caches, and infrequently used screens, then monitor JavaScript errors, binding errors, and execution recovery on rollout.

Each phase should produce reviewable outputs and a suitable rollback plan. Never assume rolling back UI assets means every session/snapshot remains readable after runtime or data structure changes.

## 15. Example Evaluation of a Reservation Screen

Hypothetical current state:

```text
Reservation flow pauses at review.
Tiles composes baseLayout + body + messages.
Spring.AjaxEventDecoration sends refreshQuote.
Dojo manages arrival date and room type code.
Response updates only messages and body.
Next transitions the flow to payment.
```

An evaluation report might record:

| Dependency | Functionality Currently Provided | Plan and Verification Conditions |
| --- | --- | --- |
| DateTextBox | Date picker, normalizes submitted value | Replace input matching server date contract; test locales and boundary dates |
| FilteringSelect | Displays room name, submits room code | Preserve label/ID separation; test invalid choices |
| AjaxEventDecoration | Sends `refreshQuote` and patches response | Temporarily switch `refreshQuote` to full-page or implement new fragment protocol |
| Tiles layout | Shared header/body/messages | Migrate layout composition; check all related view logic |
| Fragment renderer | Renders messages/body individually | Remove dependency or build matching renderer; do not just rename template extensions |
| Flow XML | Navigation and binding | Keep event/model/outcome contracts; adjust render tags where needed |

Assuming the immediate target is a Jakarta runtime, layouts and renderers tied to Tiles are blockers to resolve. Keeping certain Dojo widgets as standalone static assets can be a transitional choice if browser compatibility and request contracts are verified; do not infer that doing so keeps server-side Tiles integration intact.

If product requirements allow a full-page reload when recalculating quotes, you can trim Ajax scope in the first wave. If in-place updates are mandatory, allocate dedicated work for new fragment handling and widget lifecycles.

## 16. Common Misconceptions

**"We don't use `spring-js` Java classes, so we can delete all of `Spring.js`."**

Not necessarily. JSPs or bundles may still call client APIs, or rely on the adapter to handle Ajax and redirects.

**"Tiles only handles layout, so swapping templates is enough."**

This fails if fragment rendering, definition inheritance, or preparers participate in flow requests.

**"For Dojo, we just need to tweak CSS so the UI looks the same."**

False for widgets performing value conversions, managing hidden fields, validating inputs, and owning lifecycles.

**"Server validation exists, so dropping client validation changes nothing."**

Correctness may stay intact, yet UX, request timing, and error presentation still change. Evaluate and test against product requirements.

**"Upgrading Web Flow means abandoning the flow model."**

No. Audit deprecated layers and compatibility, while states, events, and subflows can remain if they still fit the journey.

## 17. Hands-On Exercise and Completion Criteria

Choose a legacy flow using Spring JavaScript or Tiles:

1. Create a table separating Spring JS, Dojo/Dijit, view resolvers, Tiles, and the flow engine.
2. Capture one successful request/response, one validation error, and one lost-session case.
3. Cross-check actual dependencies against the target version's baseline and APIs.
4. Map every fragment used by the screen.
5. Pick one interaction to migrate, stating the preserved contract and intentional changes.
6. Write tests verifying events, binding, validation, navigation, and side effects.
7. Define conditions for removing legacy dependencies/assets and handling old browser tabs hitting the new server.

Complete when the evaluation clearly shows which component owns each behavior, where upgrade blockers sit, and what evidence proves the replacement preserves the journey.

## 18. Reference Documentation

- [Spring Web Flow 2.5 — What's New](https://docs.spring.io/spring-webflow/docs/2.5.0.RELEASE/reference/html/whatsnew.html): deprecations and Spring JavaScript module changes.
- [Spring JavaScript Quick Reference 2.5.x](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/spring-js.html): identifying decorations, widgets, and legacy resources.
- [Spring Web Flow 2.5.x — Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/spring-mvc.html): mappings, view resolution, and legacy flow handlers.
- [Spring Framework 6.0 Release Notes](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-6.0-Release-Notes): Jakarta baseline and removal of Tiles integration.
- [Spring Web Flow 3.0 Released](https://spring.io/blog/2023/07/13/spring-web-flow-3-0-0-released/): context on Jakarta migration and replacing Tiles in the sample.
- [Apache Attic — Tiles](https://attic.apache.org/projects/tiles.html): project retirement status.
- [Dojo Toolkit 1.10 — Dijit Form](https://dojotoolkit.org/reference-guide/1.10/dijit/form.html): form widget behavior, validation, and submitted values.

These examples are educational material and have not been run against your specific application. When applying them, lock source/target versions and inspect actual artifacts; old docs help explain legacy systems but never replace the APIs and release notes of your target version.
