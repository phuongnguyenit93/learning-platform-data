# Comparing Flow Engine Testing with HTTP Testing

In **Spring Web Flow (SWF)**, a web journey can move through multiple **states**, receive **events**, apply **transitions**, store data in **scopes**, invoke **subflows**, and perform **form binding** and **validation** before ending. When writing tests for such a journey, there are two different questions:

- **Does the flow engine transition to the right states and preserve the right data?**
- **Can an actual user sending HTTP requests through Spring MVC complete that journey?**

Flow execution tests primarily answer the first question. HTTP integration tests answer the second question, covering things the flow engine does not simulate on its own: URL mapping, session/cookie handling, flow execution keys, HTML forms, event parameters, Spring Security, view resolvers, and HTTP responses.

This lesson belongs to the **Integration Testing** chapter of the **SPRING_WEB_FLOW** module. We will use the same multi-step registration process to compare the two testing layers, design a non-redundant test suite, and identify defects that only surface when going through HTTP.

## 1. Two Different Testing Boundaries

The following diagram illustrates the request path in a web application:

~~~mermaid
flowchart TB
    B["Browser / HTTP client"] --> H["Spring MVC / FlowHandlerMapping"]
    H --> A["FlowHandlerAdapter and FlowExecutor"]
    A --> F["Flow definition: state, event, transition"]
    F --> S["Flow scope, action, validation, subflow"]
    F --> V["View resolver / JSP / Thymeleaf"]
    V --> B

    T1["Flow execution test"] -. "Start, signal event, inspect state/scope" .-> F
    T2["HTTP integration test / MockMvc"] -. "GET/POST, session, headers, form" .-> H
~~~

**Flow execution testing** typically starts a flow definition inside SWF's test harness, simulates events, and verifies the current state. It is useful for verifying the state transition graph, transition conditions, actions, validation, and scope variables.

**HTTP testing** sends requests to the application's actual endpoints, letting Spring MVC locate the flow and SWF process the execution according to the registered configuration. It tests how views are rendered, event parameter names, URLs containing execution keys, session retention, and responses when subsequent requests arrive.

| Comparison Dimension | Flow Execution Testing | HTTP Integration Testing |
|---|---|---|
| Entry point | Flow definition and flow test harness | URL mapped by Spring MVC |
| How actions are triggered | Calling the harness's start/signal event operations | GET/POST with parameters and session/cookie |
| Strongest verification | State, event, transition, flowScope, action, subflow | Handler mapping, request binding, view rendering, session, security, redirect |
| Sees actual HTML? | Usually not, unless manually wired with a renderer | Yes, if the test configures the real renderer and views |
| Sees HTTP status codes? | Not the focus | Yes: 200, 302, 400, 403… depending on contract |
| Detects forms sending wrong event names? | No, if signaling events directly | Yes |
| Detects view resolver/template errors? | Usually not | Yes |
| Speed and diagnostics | Usually fast, focused errors at state/action | Usually heavier, but covers integration |
| Dependent services | Easy to use stubs/mocks | Can use mocks or test services/DB |
| Conclusion when PASSING | Flow engine runs properly for simulated inputs | The tested HTTP path works under the test configuration |

**Do not treat the two types of tests as equivalent.** A flow test can PASS even if a form uses `_eventId_save` while the XML only defines a `confirm` transition. Conversely, an HTTP test might verify the UI renders properly while failing to assert that values actually remain in `flowScope` after going back a step.

## 2. A Shared Business Scenario

Let's build a registration flow consisting of three parts:

1. **contact**: enter full name and email.
2. **review**: review the information, with the option to go back and edit.
3. **persist**: call the service to create the registration and end at **completed**.

The flow also includes **cancelled** so users can cancel without saving. A temporary model is kept in `flowScope` so the same draft is preserved across requests.

~~~mermaid
stateDiagram-v2
    [*] --> contact
    contact --> review: next [valid]
    contact --> contact: next [validation fail]
    contact --> cancelled: cancel
    review --> contact: back
    review --> persist: confirm
    persist --> completed: success
    cancelled --> [*]
    completed --> [*]
~~~

A simple XML flow example illustrating the role of each testing layer:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft"
         class="com.example.registration.RegistrationDraft"/>

    <view-state id="contact"
                view="registration/contact"
                model="draft">
        <binder>
            <binding property="fullName" required="true"/>
            <binding property="email" required="true"/>
        </binder>

        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review"
                view="registration/review"
                model="draft">
        <transition on="back" to="contact"
                    bind="false" validate="false"/>
        <transition on="confirm" to="persist"
                    bind="false" validate="false"/>
    </view-state>

    <action-state id="persist">
        <evaluate expression="registrationService.save(draft)"
                  result="flowScope.registrationId"/>
        <transition on="success" to="completed"/>
    </action-state>

    <end-state id="completed"
               view="registration/completed"/>
    <end-state id="cancelled"
               view="registration/cancelled"/>
</flow>
~~~

In this example, `registrationService` is an application Spring bean and can be replaced with a stub in tests. The `save` method returns an ID upon success. If it throws an exception, SWF **does not automatically turn the exception into a `failure` event**. An application wanting to allow retries must define its own error-handling mechanism, such as an action returning a controlled business result or an appropriate exception handler.

A draft class for binding:

~~~java
package com.example.registration;

import java.io.Serializable;

public class RegistrationDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String fullName;
    private String email;

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
~~~

The flow above is for illustration. When applying it to a project, you need to provide the flow registry, executor, view resolver, `registrationService` bean, corresponding forms, and data validation. Specific view paths and HTTP URLs depend on the application configuration.

## 3. Flow Engine Testing: Working Directly with Execution

SWF provides specialized test classes such as `AbstractFlowExecutionTests` and `AbstractXmlFlowExecutionTests` in the `org.springframework.webflow.test.execution` package family in SWF 2.x versions. Depending on the version and how the application manages flow definitions, additional configuration for resource paths or the builder context may be required.

The typical approach involves these steps:

1. Load the flow definition to be tested.
2. Configure fake services (mock/stub), input data, and `ExternalContext` if needed.
3. Invoke the operation to start the flow.
4. Signal events such as `next`, `back`, or `confirm`.
5. Assert the state, scope variables, action outcomes, and validation messages.

A concise example using the SWF 2.x testing API:

~~~java
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;
import org.springframework.webflow.test.MockFlowBuilderContext;

public class RegistrationFlowTests
        extends AbstractXmlFlowExecutionTests {

    private final RegistrationServiceStub service =
            new RegistrationServiceStub();

    @Override
    protected void registerMockServices(MockFlowBuilderContext context) {
        context.registerBean("registrationService", service);
    }

    public void testStartsAtContact() {
        startFlow();

        assertCurrentStateEquals("contact");
        assertNotNull(getFlowScope().get("draft"));
    }

    public void testNextThenBackKeepsDraft() {
        startFlow();

        RegistrationDraft draft =
                (RegistrationDraft) getFlowScope().get("draft");
        draft.setFullName("Lan");
        draft.setEmail("lan@example.test");

        signalEvent("next");
        assertCurrentStateEquals("review");

        signalEvent("back");
        assertCurrentStateEquals("contact");

        RegistrationDraft afterBack =
                (RegistrationDraft) getFlowScope().get("draft");
        assertEquals("Lan", afterBack.getFullName());
        assertEquals("lan@example.test", afterBack.getEmail());
    }
}
~~~

In the example, `RegistrationServiceStub` is a project-provided test double. The test harness may need additional configuration to locate the XML resource properly; class/method names must be checked against the SWF version used by the project before compiling.

**Important limitation of this test:** it **directly sets** `draft.fullName` and `draft.email` and then signals the event. Thus, we have verified the transition and model lifecycle, **not HTTP form binding**. An HTML form mistakenly sending `mail` instead of `email` could still slip past this test.

### Testing Binding at the Flow Engine Level

If you also want to test binding inside a flow test, construct a `MockExternalContext` with the corresponding request parameters, use the version-appropriate start/signal event API that accepts a context, and then assert the model after SWF processes the request. This object simulates request data, but it is **not** a real HTTP request passing through `DispatcherServlet`.

You can separate these into distinct test cases:

| Test | How is data provided? | What is proven? |
|---|---|---|
| `nextKeepsDraft` | Directly setting the model in flow scope | State and data are preserved across transitions |
| `nextBindsEmail` | `MockExternalContext` with `email` parameter | The view-state's binder updates valid fields |
| `invalidEmailShowsError` | Invalid input + validator configured for the state | Remains on the state and has a field-bound message |
| `confirmCallsSaveOnce` | Flow enters action-state with a stub recording call count | Confirm event triggers the action the right number of times |

Flow engine testing is particularly useful when a flow has many branches, guards, or subflows. For instance, if the `next` transition is only taken when a business condition is true, you can set up different inputs and assert the corresponding states without booting the entire HTTP layer.

## 4. HTTP Testing: Going from URL to View and Back

An HTTP integration test must pass through components close enough to the actual runtime configuration:

~~~mermaid
sequenceDiagram
    participant T as HTTP Test / MockMvc
    participant M as Spring MVC
    participant W as Spring Web Flow
    participant V as View Renderer

    T->>M: GET /registration
    M->>W: Locate flow and start execution
    W->>V: Render contact, model, and execution URL
    V-->>T: HTTP response + form
    T->>M: POST action URL + _eventId_next + fields + session
    M->>W: Resume execution by key
    W->>W: Bind, validate, transition
    W->>V: Render review or contact with errors
    V-->>T: HTTP response / redirect
~~~

Items that must be preserved across requests include the **session**, flow execution key, and required security data (for example, the CSRF token when security is enabled).

### Configuration Components That Must Exist

To properly test the HTTP path, the test environment needs to load:

- Spring MVC mappings to flows (typically via `FlowHandlerMapping` and `FlowHandlerAdapter`).
- `FlowExecutor`, flow registry, and execution repository according to the application configuration.
- Real view resolvers/templates or an equivalent test renderer.
- The security filter chain if the scope includes authentication, authorization, or CSRF.
- Beans invoked by the flow and a test data store matching the test scope.

If using Spring Boot with servlet/MVC, you can use `@SpringBootTest` combined with `@AutoConfigureMockMvc`. For traditional Spring MVC applications, test configuration typically uses `@WebAppConfiguration`, `@ContextConfiguration`, and `MockMvcBuilders.webAppContextSetup(...)`. **Do not assume `@WebMvcTest` loads all SWF beans by default**, because a slice test may omit the flow registry or flow executor.

### Sketching an HTTP Test with MockMvc

The example below shows the structure to verify. The two helper functions `formAction` and `renderFollowingRedirect` are intentionally left as test-suite helpers, because HTML extraction, URL decoding, and redirect handling depend on the actual views.

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class RegistrationHttpIT {

    @Autowired
    MockMvc mvc;

    @Test
    void validFormOpensReview() throws Exception {
        MvcResult start = mvc.perform(get("/registration"))
                .andExpect(status().isOk())
                .andReturn();

        MockHttpSession session = (MockHttpSession)
                start.getRequest().getSession(false);

        String html = start.getResponse().getContentAsString();
        String action = formAction(html, "contactForm");

        MvcResult next = mvc.perform(
                post(action)
                    .session(session)
                    .with(csrf())
                    .param("_eventId_next", "")
                    .param("fullName", "Lan")
                    .param("email", "lan@example.test"))
                .andReturn();

        String page = renderFollowingRedirect(next, session);
        assertThat(page).contains("Confirm");
        assertThat(page).contains("lan@example.test");
    }

    // formAction: parse <form id="contactForm" action="...">,
    // decode HTML entities and preserve the execution key.
    //
    // renderFollowingRedirect: if HTTP 3xx, request Location
    // with the same session; otherwise return response body.
    //
    // Imports, helpers, Security test support and application
    // configuration are intentionally project-specific.
}
~~~

This is an **annotated integration skeleton**, not a complete Java class you can copy and run immediately without providing helpers, imports, views, and beans. If the test does not enable Spring Security, `.with(csrf())` may not be needed; if enabled, you need the Spring Security Test dependency and must ensure a valid token. When implementing, use the actual URL generated by the form rather than fabricating an execution key.

In many SWF applications, form submissions use a button name like `_eventId_next` to trigger the `next` event; the form URL contains execution identification, commonly via an `execution` parameter. Details can vary by view technology and configuration; **always extract the URL from the HTML response**. Hardcoding a value like `execution=e1s1` makes tests brittle when sequence generation or execution storage changes.

### How Far Does MockMvc Test?

`MockMvc` simulates the Servlet/Spring MVC layer without opening a real network socket. It is suitable for testing mappings, filters, mock sessions, HTML rendering, and server responses. However, it **does not execute browser JavaScript**, does not verify CSS/UI behavior, does not prove cookies work across a real browser, and does not test external HTTP proxies/load balancers.

If the workflow depends on JavaScript, AJAX partial rendering, SameSite cookie policies, reverse proxies, or browser Back/Refresh behavior, you should add tests with a real browser or end-to-end tests against a running HTTP port.

## 5. Comparing Test Cases by Behavior

Use **the same business contract**, observed at two different boundaries.

| Scenario | What Flow Execution Test Should Assert | What HTTP Integration Test Should Assert |
|---|---|---|
| Starting the journey | Initial state is `contact`; draft exists | GET right URL succeeds; form renders; action URL is valid |
| Clicking Next (valid) | Moves to `review`, draft retains data | POST with right event/fields/session; Review view displays data |
| Missing/invalid email | Does not transition; has error on `email` | Form displays error next to email field; other inputs preserved |
| Clicking Back | Returns to `contact`; draft is not reset | Form sends `_eventId_back`, previous values appear |
| Clicking Cancel | Ends in `cancelled` branch; save not called | Cancel request goes to expected page and creates no data |
| Confirm succeeds | Save action is called properly and flow ends | Confirm request reaches result page, data saved properly |
| Action returns business error | Transitions to designed error branch | Useful error message shown, no stack trace leaked |
| Stale/invalid execution key | Test harness can verify invalid execution if supported | HTTP returns response/redirect per expiration policy |
| Two concurrent flows | Two executions have separate flowScopes | Two sessions or two executions in the same session do not overwrite |
| CSRF/authorization | Outside default scope of state tests | Filter rejects invalid requests according to policy |

Top rows should exist at **both layers** in concise form, without blindly duplicating every input combination. Complex navigation branches can be thoroughly tested in flow tests; the HTTP layer selects key paths to prove wiring, forms, sessions, and security work together.

## 6. Testing Validation and Form Binding Without Fooling Yourself

The most common mistake is a test that sets values directly on the model and then concludes "form binding works." In reality, the flow never received data from HTTP.

To test accurately:

1. **At the flow engine**, verify the validator creates errors on the right field/source and stays in the expected state. If testing the binder at this layer, you must use `MockExternalContext` with request parameters.
2. **At HTTP**, submit exact field names matching the real HTML (`email`, `contact.email`, ...), the `_eventId_next` event, session, and required tokens.
3. After the server responds, check that the error is rendered in the right place, rather than only asserting status 200.
4. Ensure clicking `back` or `cancel` is not blocked by current-step validation when the flow deliberately configures `bind="false" validate="false"`.
5. Try adding parameters outside the whitelist, such as `approved=true`, and verify the system does not update disallowed fields. The service must still enforce authorization and business invariants before saving.

### Distinguishing Type Conversion Errors from Validation Errors

Suppose a scheduling step has a `startDate` field of type `LocalDate`. The value `startDate=abc` may fail immediately at **conversion/binding**. The value `startDate=2027-01-01` converts validly but may violate a rule like "cannot select too far in the future."

The two errors need separate tests because the logic executes in different places. If you only test the validator, the application might still throw unexpected conversion errors or display incorrect messages.

### Testing Invalid Input Must Preserve Valid Data

An email error should not wipe out the full name already entered. When testing over HTTP, assert both the error message region and that input values are retained after rendering. This is where a flow test asserting only state is insufficient to prove UX.

## 7. Testing Sessions and Flow Execution Keys

SWF typically stores flow executions at the session layer or in a configured repository, and the client sends back the execution key to continue. Tests must recognize that **the execution key is an opaque value issued by the framework**, not an ID to increment or guess manually.

A standard HTTP path:

1. GET the flow entry endpoint.
2. Read the action URL or hidden field carrying the execution key from the HTML.
3. Send a POST with the current action/key and the right session.
4. Read the new response; if the next step generates a new URL/key, extract it from the new response.
5. Repeat until the flow completes.

Do not reuse the same old execution key for every POST if the actual repository issues new snapshot keys across steps. Depending on the execution repository and history configuration, an old key might be allowed, lead to a historical state, or be rejected. **Do not write rigid assertions about that behavior without an established application contract.**

### Testing Two Journeys in the Same Session

A user might open two registration tabs. A proper design usually requires two independent executions, each keeping its own draft.

~~~text
Session S
├── Execution A → flowScope.draft.email = a@example.test
└── Execution B → flowScope.draft.email = b@example.test
~~~

The test should start **two new flow executions** within the same session, extract two distinct action URLs, POST separately to each execution, and verify results do not mix. If the application manually stores the draft in a fixed `HttpSession` attribute, two tabs can overwrite each other even though isolated flow tests all PASS.

### Expired Sessions and Duplicate Requests

Cases worth testing at the HTTP layer:

- A request using a nonexistent execution key or an expired session.
- Resubmitting the same request after completion.
- Refreshing the Review page.
- A user clicking Back and submitting a form from an older snapshot.
- Two nearly concurrent requests to the same execution.

The right outcome depends on application policy: a session-expired notice, redirect to entry point, controlled HTTP error, rejection of stale submission, or instructions to restart. Do not assume SWF will automatically recover drafts after a session timeout. Define the behavior and write assertions accordingly.

**Note on idempotency:** Ending a flow does not automatically solve every double-click on Confirm. The service needs proper mechanisms such as unique constraints or an idempotency key to prevent duplicate records.

## 8. Testing Spring MVC, Views, and Security

This is the category of defects that flow engine tests almost never catch.

### Handler Mapping and View Resolver

A flow may have valid XML while the `/registration` URL is unmapped, resulting in 404. Or the flow reaches the `review` state, but the view resolver looks up the wrong template, resulting in 500. HTTP tests must cover at least one rendering path through each major view type.

Do not only assert `status().isOk()`. Check for meaningful elements such as headings, form IDs, event buttons, validation messages, or entered data. If the view redirects, follow `Location` using the same session before inspecting the final HTML.

### Spring Security and CSRF

If the application protects the flow with Spring Security, HTTP tests should verify:

- Can an unauthenticated user start the flow?
- Can an authorized user submit a POST with a CSRF token?
- Is a request with a missing or invalid CSRF token blocked per configuration?
- Can an unauthorized user invoke the URL/state/action directly?
- Does saving use the server-authenticated identity rather than a tamperable hidden field?

When using `MockMvc` with Spring Security Test, `.with(csrf())` helps construct valid requests for the happy path; an independent test should intentionally **omit** the token to verify protection behavior when CSRF is required. Make sure the security filter chain is loaded, because MockMvc without security filters can allow a tokenless test to PASS meaninglessly.

### Locale and Displayed Errors

If the flow uses message codes and `MessageSource`, the HTTP layer should test at least one locale switch case:

- Submit an invalid email under the `vi` locale, confirming the Vietnamese message.
- Submit the same case under the `en` locale, confirming the English message.
- Ensure state and data do not change merely because the language changed.

Flow execution tests can verify message codes or sources; HTTP tests prove that the resolver and template render the appropriate text.

## 9. Comparing Action Errors and Flow Recovery

In real journeys, errors can originate from validation, services, databases, or external systems. You should test **intentional error branches**, rather than simply throwing exceptions and hoping the flow handles them automatically.

~~~mermaid
flowchart LR
    A["review + confirm"] --> B["persist action"]
    B --> C{"Business outcome"}
    C -->|Success| D["completed"]
    C -->|Unprocessable, retryable| E["review + generic message"]
    C -->|Unrecoverable error| F["error state / exception handler"]
~~~

To make the "unable to save" branch testable:

1. Define a **service/action contract** returning explicit business outcomes, such as success or a coded failure.
2. The flow action translates that outcome into the configured event/transition.
3. For retryable errors, retain the draft and provide a safe message.
4. For unrecoverable errors, transition to an appropriate error screen or exception handler.
5. Add transaction/idempotency protection against repeated requests.

**In flow tests**, use a service stub to produce each outcome type, asserting the state and call count. **In HTTP tests**, send a real confirm request, asserting the error page, message, data remaining on Review, and retry flow. If you need to prove transaction rollbacks or database constraints, you must have appropriate data-layer tests, since pure stubs cannot verify database behavior.

## 10. Calling the Level of "Integration" by Its True Name

Having `@SpringBootTest` does not mean every system is covered. You must know which components a test is replacing.

| Setup | Real Components | What Remains Unproven |
|---|---|---|
| Flow test + stub service | Flow definition, state/transition, corresponding model/validator | MVC mapping, HTML, filters, HTTP session, database |
| MockMvc + mock service | MVC/SWF/views/filters if fully loaded | Real transactions and database/service integration |
| MockMvc + test database | Real MVC/SWF/service/persistence in test environment | Sockets, reverse proxy, browser JavaScript, external infrastructure |
| HTTP client against test server | HTTP server, cookies, endpoints, test runtime configuration | May still lack production proxy/SSO/cloud setup |
| Browser end-to-end | UI rendering, JavaScript, user navigation | Deep branch/condition coverage if lacking dedicated flow tests |

There is no need to run every layer for every commit. A sensible allocation is:

- Many **flow tests** for transition branches, guards, validation, and subflows.
- Several **HTTP integration tests** for happy paths, validation errors, Back/Cancel, flow keys, sessions, and security.
- A few **browser tests** for cases requiring JavaScript, AJAX, browser history, or real multi-tab behavior.

The goal is for each layer to prove the behavioral aspects that other layers easily miss.

## 11. Organizing Fixtures, Data, and Isolation

Multi-request tests can fail intermittently if state from a previous test lingers in the session, database, or mocks.

**For flow tests:**

- Start a fresh flow execution for each test case.
- Reset stateful service stubs before each test.
- Keep inputs, events, and expectations explicit; do not share mutable drafts across tests.
- When testing subflows, mock the input/output contract completely and assert the return path to the parent flow.

**For HTTP tests:**

- Create or hold a `MockHttpSession` per test case. Only share a session across requests of **the same journey**.
- Always extract the new flow execution URL from HTML/redirects when needed.
- Isolate test data via unique IDs/emails or intentional cleanup.
- Do not depend on test execution order within the same class.
- With a real database, verify an appropriate rollback/cleanup strategy. Do not assume test-side `@Transactional` always covers transactions running on another thread or server.

**For retryable error tests:** use a fake service whose state can switch from failure to success, verify no bad record exists after the failure, then retry and ensure only **one** final business outcome is recorded.

## 12. Designing a Non-Redundant Test Matrix

A compact matrix can serve as a starting point for an exercise:

| ID | Objective | Primary Layer | Core Assertion |
|---|---|---|---|
| F01 | Initial state and draft | Flow engine | `contact`, non-null draft |
| F02 | Next/Back retains data | Flow engine | `review → contact`, data not reset |
| F03 | Email validation | Flow engine | Stays on `contact`, error on `email` |
| F04 | Confirm invokes service | Flow engine | Correct action and call count |
| F05 | Subflow returns result | Flow engine | Correct output mapping/transition back to parent |
| H01 | Open flow via endpoint | HTTP | Expected status/view/form |
| H02 | POST valid form | HTTP | Right fields, event, session, execution URL |
| H03 | Invalid email displays error | HTTP | Error beside field, other values retained |
| H04 | Back/Cancel | HTTP | Right form event, not blocked by validation |
| H05 | CSRF and authorization | HTTP | Missing token/unauthorized request blocked |
| H06 | Expired session/key | HTTP | Controlled response per contract |
| H07 | Two executions in session | HTTP | Data does not leak between two flows |
| H08 | Confirm and retry | HTTP + database | No duplicate records created |
| B01 | Real AJAX/back/refresh | Browser (if needed) | UI/JS and page history behave properly |

The matrix above is a **design example**, not a requirement to have this exact test count for every application. Add cases based on actual transitions, guards, side effects, and risks in your project's flow.

### Diagnostic Naming Conventions

Test names should state **input – action – expectation**, for example:

~~~text
givenValidContact_whenNext_thenReviewReceivesDraft
givenMissingEmail_whenNext_thenStayOnContactWithFieldError
givenReview_whenBack_thenContactKeepsPreviousValues
givenExpiredExecutionKey_whenPost_thenShowSessionExpiredPage
givenSubmittedRegistration_whenConfirmAgain_thenNoDuplicateRecord
~~~

When a test fails, its name and assertions should pinpoint which part of the contract broke.

## 13. Diagnosing When One Layer PASSES and the Other FAILS

**Flow test PASSES, HTTP test gets 404:** check `FlowHandlerMapping`, the flow registry, URLs, and handler mapping ordering. This is usually an MVC configuration error.

**Flow test PASSES, HTTP test stays on the old state:** check the form action URL, flow execution key, event parameter name, and binding data. The POST might not actually be triggering the `next` event, or validation is preventing the transition.

**Flow test PASSES, HTTP test returns 500:** check the view resolver, template paths, model attributes, and rendering errors; flow tests usually do not render HTML.

**Flow test PASSES, HTTP test gets 403:** check the filter chain, authentication/authorization, and CSRF; a direct `signalEvent` call bypasses security filters.

**HTTP test PASSES but flow test reports wrong transition:** check whether the HTTP test only asserted status 200 or actually asserted the rendered state/context. A 200 page alone does not prove the user landed on the right step.

**HTTP test fails to reproduce a multi-tab bug:** the test may have accidentally used two different sessions. To test two executions in the same session, reuse one session while starting two separate flows.

**Flaky tests (alternating PASS and FAIL):** check for reused snapshot execution keys, unreset mocks, duplicate DB data, system clock dependencies, or parallel tests sharing state. Do not "fix" flakiness with fixed sleeps; investigate synchronization and isolation conditions.

## 14. Practice: Comparing Three Paths

Use the registration process from Section 2, adding email validation and a persistence service. Write two parallel groups of tests.

**Group A – Flow engine:**

1. Start the flow; verify state `contact` and that the draft exists.
2. Populate a valid model, signal `next`; verify state `review`.
3. Signal `back`; verify `contact` and that the entered email is preserved.
4. With invalid input, verify the validator creates an error attached to field `email`.
5. Signal `confirm`; verify the service stub is called exactly once when conditions are valid.

**Group B – HTTP:**

1. GET the flow URL; verify the form and capture the session.
2. Extract the form action/execution URL from HTML.
3. POST event `next` and valid data, sending session and CSRF if needed; verify the Review page.
4. Enter an invalid email, verify the error text next to the field and that other data is retained.
5. Test `back` and `cancel` using the actual button names.
6. Open two flow executions using the same session, entering two different emails; verify they do not overwrite each other.
7. Send a request with an expired/nonexistent execution key; assert the response per application policy.

Next, intentionally rename the form button from `_eventId_next` to `_eventId_go` without modifying the XML. Prediction: **the flow test calling `signalEvent("next")` can still PASS; the HTTP test will expose that the request no longer fires the right event**. This is a classic demonstration of coordinating both testing layers.

### Self-Check Questions

**1. If a test calls `signalEvent("next")` and transitions to the right state, does that prove the JSP sends the right event parameter?** No. Neither the form nor the HTTP controller has been executed.

**2. If MockMvc returns 200, does that prove the flow transitioned to the right state?** No. You must inspect the actual view/model or appropriate state indicators, and follow redirects if present.

**3. Why shouldn't you hardcode `execution=e1s1` in tests?** Execution keys are issued by the framework/repository and can change across requests, snapshots, or configurations.

**4. Does MockMvc test JavaScript and the browser Back button?** No. For browser-dependent behavior, browser tests are required.

**5. If an HTTP test uses a mock service, does it prove data was committed to the DB?** No. You need real service/persistence tests or integration tests with an appropriate database.

**6. Why must you test two executions in the same session?** Because they can share a session while needing to isolate data per execution; overwrite bugs can be missed if each test uses its own session.

## 15. Checklist Before Considering a Multi-Step Journey Adequately Tested

- [ ] Flow tests cover initial state, transitions, guards, validation, Back/Cancel, and end branches.
- [ ] Service stubs/mocks are verified for arguments, call counts, and expected side effects.
- [ ] HTTP tests go through the actual Spring MVC endpoint and view resolver.
- [ ] POST tests use the form action or execution key extracted from actual responses.
- [ ] Sessions are properly preserved across requests within the same execution.
- [ ] Form binding is tested via request parameters, not solely by mutating the draft directly.
- [ ] Tests assert on HTML/forms/errors, not just HTTP status codes.
- [ ] The security filter chain and CSRF are loaded when within test scope.
- [ ] Cases exist for session/key errors, save failures, repeated requests, and two concurrent executions when required by the domain.
- [ ] Separate database tests exist if transaction behavior and duplicate prevention must be proven.
- [ ] Browser/JavaScript-dependent scenarios are covered by appropriate end-to-end tests.

**Remember:** **Flow engine** testing confirms the journey logic is modeled properly; **HTTP** testing confirms a user can actually walk through that journey via Spring MVC, forms, sessions, and security. The two layers complement each other. Comparing the same behavior at the right boundaries uncovers both flow definition bugs and integration defects often masked by passing state-transition tests.
