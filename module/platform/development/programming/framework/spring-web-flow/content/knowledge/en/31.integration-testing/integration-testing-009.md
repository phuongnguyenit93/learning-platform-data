# Testing Ajax and Faces UIs When Used

## 1. Purpose and Scope

A flow test can confirm the `preview` event executes properly, yet the UI still fails to update because the Ajax request omitted an input field, the response updated the wrong component, or JavaScript failed to apply the result. With Faces, there are also component lifecycles, conversion, validation, and ViewState that must run cleanly.

In the **SPRING_WEB_FLOW** module, Ajax integration testing must link three pieces of evidence: UI actions produce the right requests, requests produce the right orchestration and data outcomes, and the browser renders the updated result upon receiving the response.

After this lesson, you will be able to:

- Choose test scope matching the UI technology actually in use.
- Distinguish custom Ajax with Spring MVC from the Faces partial-response protocol.
- Verify executed regions, rendered regions, and UI parts that must stay untouched.
- Prove validation blocks navigation or business operations when data is invalid.
- Test sequential requests, flow state, ViewState, session expiration, and recovery branches.
- Design browser tests with clear wait conditions and diagnostic evidence.

**"When used" is a scoping condition.** If the application does not use Faces, do not add Faces just to have tests for this topic. If the application has no Ajax, test full-page form submissions and navigation under the existing technology. When skipping a test group, document the architectural reason; never mark Faces as tested using a test that only runs the flow engine.

Faces examples in this lesson target Spring Web Flow 3.x and Jakarta Faces 4.0. The Spring Web Flow 3.x guide requires JSF 4.0 or newer for this integration; see [JSF Integration](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#spring-faces). Browser examples use Playwright Test with TypeScript for illustration. Examples must be placed in a compatibly configured test application; they were not executed while authoring this lesson.

## 2. Identify the Right Ajax Type Before Writing Assertions

| UI Architecture | Possible Request/Response Formats | Testing Focus |
|---|---|---|
| Spring MVC with custom Ajax | JSON, HTML fragments, or custom contracts | Payload, Ajax detection, fragments, and JavaScript behavior |
| Spring MVC with Web Flow | Ajax via configured adapter and view mechanism | Events, execution keys, redirects, and updated regions |
| Faces integrated with Web Flow | Component postbacks and Faces partial responses | Execute/render, ViewState, validation, and flow events |
| Faces component libraries | Adds queuing, process/update, custom callbacks | Library behavior alongside application contract |

Do not assume every request carrying `X-Requested-With` is handled by the framework as expected. Ajax detection must align with the configured adapter and library. For Spring MVC/Web Flow, `AjaxHandler` is an integration point to match against the client side; see [Handling Ajax Requests](https://docs.spring.io/spring-webflow/docs/current/reference/#spring-js-ajax).

Do not expect a JSON response from a Faces Ajax request. Likewise, do not feed Faces parameters into a custom endpoint returning HTML fragments and treat it as a valid protocol test.

## 3. Four Boundaries to Observe

```mermaid
sequenceDiagram
    participant U as Browser
    participant H as HTTP and web integration
    participant F as Faces and Web Flow
    participant S as Business service
    U->>H: Ajax postback, view state, submitted data
    H->>F: Restore execution and view
    F->>F: Execute, conversion, validation
    alt Valid data
        F->>S: Perform designated operation
        S-->>F: Result
        F->>F: Process event and transition
    else Invalid data
        F->>F: Stay on step per policy, add messages
    end
    F-->>U: Partial response or appropriate navigation
    U->>U: Apply DOM updates and view state
```

Each boundary answers a different question:

1. **HTTP:** did the request reach the right endpoint, preserve the session, and carry required state?
2. **Framework:** was the request processed through the right lifecycle and active flow?
3. **Business:** are the model, state, and side effects right?
4. **Browser:** did the component actually update, do errors appear, and do follow-up actions still work?

HTTP 200 is only partial evidence. A partial response containing errors or an HTML login page returned after a redirect can still arrive with a final status of 200.

## 4. Execute and Render in Faces

`execute` specifies which components participate in the processing phase of the request lifecycle. `render` specifies which components are re-encoded to send back to the client. Rendering an input field does not mean its value was processed into the model. See [Jakarta EE Tutorial: Using Ajax with Jakarta Faces](https://jakarta.ee/learn/docs/jakartaee-tutorial/current/web/faces-ajax/faces-ajax.html).

Example:

```xml
<f:ajax execute="@this guests" render="messages quotePanel"/>
```

In the context of the example form below:

- The triggering button and the `guests` field must be processed.
- The messages region and quote region must be updated.
- The note field outside `render` must not have its DOM replaced by the preview action.

Component search expressions are affected by naming containers. `guests` in Facelets may become client ID `booking:guests`, or carry extra prefixes inside templates/composite components. Never guess client IDs by arbitrary string concatenation; inspect the rendered DOM and component tree. See the [f:ajax 4.0 VDL](https://jakarta.ee/specifications/faces/4.0/vdldoc/f/ajax).

For tests, distinguish three things: whether data is in the HTTP payload, whether the component participates in `execute`, and whether the final model gets updated. Depending on how a library collects form inputs, a field can appear in the payload yet sit outside the executed component set.

## 5. Test Environment Must Represent the Integration

### 5.1. Components That Must Be Present

For a genuine Faces application, the integration environment must include:

- A compatible servlet container, the application's HTTP dispatch configuration, and required filters.
- The Faces implementation, JavaScript resources, Facelets views, and Web Flow/Faces integration config.
- Flow registry, executor, repository, and beans used by the flow.
- Deterministic test data and a login mechanism if required by the journey.
- A JavaScript-capable browser to verify partial-response application.

Do not register one Faces bean in a test context and claim the entire Faces lifecycle was tested. Similarly, `MockMvc` helps verify MVC boundaries yet does not execute browser JavaScript; a test loading only an MVC context also typically omits the full Faces runtime.

### 5.2. Parts That Can Be Mocked

You can replace quoting services, payment gateways, or external APIs with controlled stubs to produce deterministic outcomes. When testing UI integration, keep the components being verified intact: HTTP routing, Faces lifecycle, Web Flow, rendering, and client JavaScript.

If you intercept Ajax requests in the browser and return canned success responses, that test only verifies the client against fake responses. It does not prove the server handles forms, validation, or transitions properly.

### 5.3. Data and Session Isolation

Each test needs its own draft or business identifier when writing data. Each browser context should have an independent session, except when deliberately testing multiple tabs in one session. Never reuse execution keys captured from another test.

For dates, currencies, or translated copy, pin locales and fixture data. Never assert against quote strings fluctuating with a live external service when that is outside the test's goal.

## 6. Sample Journey: Quote Preview

The journey has two steps:

```text
enterBookingDetails
  preview  → stay on current step, refresh quote
  proceed  → reviewBooking when data is valid
reviewBooking
  back     → enterBookingDetails
```

Fixture contract:

| Property | Value / Rule |
|---|---|
| `bookingForm.guests` | `Integer`, from 1 to 6 |
| `bookingForm.note` | Note, not processed during preview in this example |
| `bookingForm.quoteVersion` | Starts at 0, increments by one per valid preview |
| `bookingForm.quoteText` | Deterministic result from fake quoting service |
| Invalid preview | Keeps quoteVersion unchanged, displays error, does not call quoting service |
| Valid preview | Updates quote, does not create booking and does not end flow |

The `quoteVersion` counter in this example is fixture data for observing results, not a requirement to expose such technical details in production UIs. When testing real apps, use an equivalent business indicator or inspect the service in the test environment.

### 6.1. Illustrative Facelets View

The snippet assumes `bookingForm` is a flow-provided model with properly typed getters/setters and already initialized. The page lives in an app with Faces/Web Flow configured; this is not a full application bootstrap config.

```xml
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html"
      xmlns:f="jakarta.faces.core">
<h:head>
    <title>Booking Details</title>
</h:head>
<h:body>
    <h1>Booking Details</h1>
    <h:form id="booking">
        <h:outputLabel for="guests" value="Guests"/>
        <h:inputText id="guests"
                     value="#{bookingForm.guests}"
                     required="true"
                     requiredMessage="Enter number of guests"
                     converterMessage="Guests must be a whole number"
                     validatorMessage="Guests must be between 1 and 6">
            <f:validateLongRange minimum="1" maximum="6"/>
        </h:inputText>

        <h:outputLabel for="note" value="Note"/>
        <h:inputText id="note" value="#{bookingForm.note}"/>

        <h:panelGroup id="messages" layout="block">
            <h:messages/>
        </h:panelGroup>

        <h:panelGroup id="quotePanel" layout="block">
            <h:outputText id="quoteText" value="#{bookingForm.quoteText}"/>
            <h:outputText id="quoteVersion"
                          value="#{bookingForm.quoteVersion}"/>
        </h:panelGroup>

        <h:commandButton id="preview" value="Preview" action="preview">
            <f:ajax execute="@this guests" render="messages quotePanel"/>
        </h:commandButton>

        <h:commandButton id="proceed" value="Continue" action="proceed">
            <f:ajax execute="@form" render="@form"/>
        </h:commandButton>
    </h:form>
</h:body>
</html>
```

The `messages` region stays in the DOM even when there are no errors yet. If you only render the wrapper component when messages exist, the first Ajax update may fail to find the target element on the client to replace. With third-party component libraries, check their documentation for updating non-rendered targets.

### 6.2. Corresponding Flow Orchestration

```xml
<view-state id="enterBookingDetails" view="enterBookingDetails.xhtml">
    <transition on="preview">
        <evaluate expression="quoteService.refresh(bookingForm)"/>
    </transition>
    <transition on="proceed" to="reviewBooking"/>
</view-state>

<view-state id="reviewBooking" view="reviewBooking.xhtml">
    <transition on="back" to="enterBookingDetails"/>
</view-state>
```

This is an excerpt from a valid flow with registered model and service beans. The `preview` transition has no `to`, denoting in-place handling at the current step. `quoteService.refresh()` in the fixture updates `quoteText` and increments `quoteVersion` after receiving a valid model; it does not place a booking.

`action="preview"` on the command component represents the dispatching event in this integration. Never replace it with an arbitrary method name expecting Web Flow to automatically receive the same event. The guide on [Handling JSF Events With Spring Web Flow](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#spring-faces-events) describes wiring Faces events to flows.

## 7. Inspecting Requests and Partial Responses

### 7.1. What Markers Does the Request Have?

With Jakarta Faces 4.0, a standard Ajax request shows:

```text
Header:
  Faces-Request: partial/ajax

Relevant parameters:
  jakarta.faces.partial.ajax
  jakarta.faces.source
  jakarta.faces.partial.execute
  jakarta.faces.partial.render
  jakarta.faces.ViewState
```

The source name is the client ID of the actual component, e.g. `booking:preview`. Faces' header-based Ajax detection is described in [PartialViewContext 4.0](https://jakarta.ee/specifications/faces/4.0/apidocs/jakarta/faces/context/PartialViewContext.html); JavaScript parameters are described in [faces.ajax 4.0](https://jakarta.ee/specifications/faces/4.0/jsdoc/faces.ajax.html).

Applications on older stacks may use different parameter names or namespaces. Never mix Jakarta examples with an older `javax` runtime configuration without checking compatibility. Never hand-craft ViewState or execution keys to bypass view restoration.

### 7.2. Responses Must Be Parsed Structurally

For Faces Ajax, a normal response uses an XML partial response. Compact example, not a full replayable payload:

```xml
<partial-response>
    <changes>
        <update id="booking:messages"><![CDATA[...]]></update>
        <update id="booking:quotePanel"><![CDATA[...]]></update>
    </changes>
</partial-response>
```

Real responses may also contain view-state updates or other directives. The protocol includes error and redirect elements; therefore, merely searching for the string `quotePanel` in the body does not prove a successful update arrived. See [Jakarta Faces 4.0, partial processing and response](https://jakarta.ee/specifications/faces/4.0/jakarta-faces-4.0.html).

In a test for a successful preview action, verify:

- Appropriate HTTP status and content type.
- Valid XML parse with root element `partial-response`.
- No unexpected error or redirect elements.
- Updates present for the regions required by the fixture contract.
- Final DOM contains the updated data and subsequent actions still succeed.

Do not snapshot entire ViewState or execution key strings. Those values depend on runtime and state-saving mechanisms; test usability across a request sequence instead of comparing against constants.

## 8. Playwright Test Example

Assumes the test app is running, `baseURL` is configured, `/spring/booking` launches a new flow, no unhandled login gate blocks entry, and fixture data follows Section 6. The example form adds no extra naming containers, so client IDs begin with `booking:`.

### 8.1. Helper to Await the Right Response and Verify Protocol

```ts
import { test, expect, type Page, type Response } from '@playwright/test';

async function clickFacesAjax(
  page: Page,
  sourceClientId: string,
  buttonName: string,
): Promise<Response> {
  const responsePromise = page.waitForResponse(response => {
    const request = response.request();
    const form = new URLSearchParams(request.postData() ?? '');
    return request.method() === 'POST'
      && request.headers()['faces-request'] === 'partial/ajax'
      && form.get('jakarta.faces.source') === sourceClientId;
  });

  await page.getByRole('button', { name: buttonName, exact: true }).click();
  return await responsePromise;
}

async function expectPreviewResponse(page: Page, response: Response) {
  expect(response.status()).toBe(200);
  expect(response.headers()['content-type'] ?? '')
    .toMatch(/(?:text|application)\/xml/i);

  const xmlText = await response.text();
  const parsed = await page.evaluate(text => {
    const document = new DOMParser().parseFromString(text, 'application/xml');
    return {
      root: document.documentElement.localName,
      parseErrors: document.getElementsByTagName('parsererror').length,
      errors: document.getElementsByTagName('error').length,
      redirects: document.getElementsByTagName('redirect').length,
      updateIds: Array.from(document.getElementsByTagName('update'))
        .map(node => node.getAttribute('id')),
    };
  }, xmlText);

  expect(parsed.parseErrors).toBe(0);
  expect(parsed.root).toBe('partial-response');
  expect(parsed.errors).toBe(0);
  expect(parsed.redirects).toBe(0);
  expect(parsed.updateIds).toContain('booking:messages');
  expect(parsed.updateIds).toContain('booking:quotePanel');
}
```

Register the response listener before clicking to avoid missing fast responses. Matching by `source` avoids picking up polling or unrelated Ajax requests. Waiting for responses is documented in [Playwright Page.waitForResponse](https://playwright.dev/docs/api/class-page#page-wait-for-response).

This helper targets URL-encoded forms and the protocol shown; for multipart forms or libraries using custom transports, adjust request matching accordingly. Assertions on update IDs reflect this fixture's contract, not a universal rule that every Faces app always updates those exact two regions.

### 8.2. Invalid Validation, Fix, and Follow-Up Request

```ts
test('preview validates input and remains usable after partial updates',
  async ({ page }) => {
    const pageErrors: string[] = [];
    page.on('pageerror', error => pageErrors.push(error.message));

    await page.goto('/spring/booking');
    await expect(page.getByRole('heading', {
      name: 'Booking Details', exact: true,
    })).toBeVisible();

    const guests = page.getByLabel('Guests', { exact: true });
    const note = page.getByLabel('Note', { exact: true });
    const messages = page.locator('[id="booking:messages"]');
    const revision = page.locator('[id="booking:quoteVersion"]');
    const viewState = page.locator(
      '[id="booking"] input[name="jakarta.faces.ViewState"]',
    );

    await expect(revision).toHaveText('0');
    await expect(viewState).toHaveCount(1);
    await expect(viewState).not.toHaveValue('');

    await note.fill('Keep current input');
    const originalNoteElement = await note.elementHandle();
    if (!originalNoteElement) throw new Error('Missing note element');

    await guests.fill('0');
    const invalid = await clickFacesAjax(page, 'booking:preview', 'Preview');
    await expectPreviewResponse(page, invalid);
    await expect(messages).toContainText('Guests must be between 1 and 6');
    await expect(revision).toHaveText('0');

    await guests.fill('2');
    const valid = await clickFacesAjax(page, 'booking:preview', 'Preview');
    await expectPreviewResponse(page, valid);
    await expect(revision).toHaveText('1');
    await expect(messages).not.toContainText('Guests must be between 1 and 6');
    await expect(note).toHaveValue('Keep current input');
    expect(await originalNoteElement.evaluate(node => node.isConnected))
      .toBe(true);
    await expect(viewState).not.toHaveValue('');

    await guests.fill('3');
    const next = await clickFacesAjax(page, 'booking:preview', 'Preview');
    await expectPreviewResponse(page, next);
    await expect(revision).toHaveText('2');
    await expect(note).toHaveValue('Keep current input');
    expect(pageErrors).toEqual([]);
    await originalNoteElement.dispose();
  });
```

Playwright DOM assertions wait for conditions within a bounded timeout; never add `sleep` hoping Ajax has finished. See [Playwright Assertions](https://playwright.dev/docs/test-assertions).

The revision value proves the fixture processed valid previews per contract. To prove unconditionally that the service was not called when validation failed, pair with server-side call recording or business data assertions; an unchanged UI alone is not complete proof for every side effect.

Holding a reference to the note element detects whether that DOM node got replaced during this scenario. The note text remaining in the browser does not prove it was saved to the server model: this field was intentionally excluded from preview's `execute`.

ViewState is not required to change its string value on every request. The test checks that view state exists and remains usable across multiple postbacks. State-saving mechanisms may reuse representations while staying valid.

`pageerror` catches unhandled JavaScript exceptions; it does not replace observing Faces error callbacks or component library error hooks. Protocol and DOM assertions supply complementary proof of each request's outcome.

## 9. Testing Transitions Between Two Views

Once preview works, add another test walking across state transitions:

```text
Given: enterBookingDetails has a valid guest count.
When: clicking Continue via Ajax.
Then: reviewBooking UI appears according to configured navigation.
And: guest count on the review step matches the entered value.
When: clicking Back.
Then: input step returns with the right draft.
When: running preview once more.
Then: request executes normally against the active view/flow.
```

A view-changing response may differ from an in-view partial update response. Do not blindly apply `expectPreviewResponse()` to every transition: navigation contracts may use a partial redirect or another update mechanism depending on integration.

Assertions should target user-visible views and displayed data. If you need to verify exact state IDs, combine with a flow executor observer or listener in the test setup. Never expose internal state IDs in production UI just for test convenience.

A "transition forward → go back → Ajax again" sequence frequently uncovers bugs missed by isolated preview tests: stale form actions, out-of-sync ViewState, stale execution keys, or components failing to reinitialize properly.

## 10. Scenario Matrix to Include

| Scenario | What to Observe in UI | What to Verify Server-Side |
|---|---|---|
| Valid preview | Quote updates, stays on step | Right model, service invoked properly |
| Missing required field | Error in message region | Blocked task did not run due to validation |
| Invalid number format | Conversion error shown | Model not updated with invalid value |
| Out of valid range | Validation error shown | Does not advance step |
| Execute omits a field | Matches old/new data policy | Confirm processed component set and received model |
| Render omits messages | Catches invisible errors | Server queued message yet client never updated region |
| Consecutive updates | Follow-up request still works | View state and execution stay linked properly |
| View transition via Ajax | Destination step appears properly | Transition and output mapping succeed |
| Transient service error | Recoverable UI, button not stuck spinning | Recovery branch keeps draft and avoids fake success |
| Expired session/execution | Recovery or re-login per policy | Does not reuse another execution's data |
| Two rapid confirmations | Consistent outcome | No duplicate business transactions created |
| Faces assets fail to load | Catches non-functional buttons | Resource mapping and deployment paths are right |

From this table, pick rows relevant to your application and tie each row to concrete assertions. You do not need one giant end-to-end test covering every combination; keep tests focused at the right boundaries, supplemented by a few representative browser journeys.

## 11. Session Expiry, Service Errors, and Redirects

### 11.1. Session Expiry Between Two Ajax Operations

Test procedures must trigger the exact session-expiration or lost-execution condition in the test environment. Clearing client cookies, invalidating the server HTTP session, and evicting an execution snapshot are different scenarios; name tests accurately after the condition induced.

After inducing the failure, trigger an action from the open view and verify:

- The user receives the designed recovery outcome or login prompt.
- Login-page HTML is never injected into the quote panel.
- No infinite request loops or permanently spinning loaders occur.
- Drafts are retained or cleared according to published policy, never leaking across executions.
- After completing recovery, the user can start or continue a valid journey.

Do not assume flow listeners will observe every error: execution lookup or view restoration errors can happen before flow business logic runs.

### 11.2. Business Errors vs Transport Errors

A service returning an invalid outcome, a server exception, HTTP 500, and a dropped connection are distinct scenarios. Each requires a policy for messaging, draft state, and retryability.

Using Playwright to abort a request tests client behavior under transport failures. Using a stub service throwing errors on the server verifies application error handlers and recovery branches. Never treat the two techniques as full substitutes for each other.

### 11.3. Redirects in Ajax

An HTTP client that auto-follows redirects may receive a final 200 body and mask unintended navigation. When debugging redirect issues, capture the response chain and inspect the client mechanism used to navigate.

With Faces, distinguish redirects encoded inside the partial-response XML from regular HTTP redirects. With custom Spring MVC Ajax, mechanisms may differ. Test contracts must match the configured adapter rather than an arbitrary pattern invented by the test author.

## 12. Concurrency, Multiple Tabs, and Duplicate Side Effects

Two sequential preview requests are not equivalent to two concurrent transaction confirmations. If the product has a final confirm button, test duplicate protection at the service and persistence layers, even when the UI disables the button.

Faces libraries may queue Ajax requests. Rapidly double-clicking and seeing normal results does not prove the server is safe under true concurrency. To test server-side contention, set up a controlled synchronization point and verify repository locking rules alongside business deduplication.

With two tabs, distinguish:

- Two tabs opening two independent executions: drafts and outcomes must never mix.
- Two tabs acting on one execution or stale snapshot: conflict outcomes must follow policy.
- Two browser contexts in different sessions: must never share private conversation data.

Never hardcode assumptions that "keys always change" or "keys always stay the same." Test key usability, data isolation, and flow continuation directly.

## 13. Keeping Tests Stable and Easy to Diagnose

### 13.1. Waiting on the Right Conditions

Wait for the request triggered by the action, then wait for the DOM to reach the business condition. Never use `networkidle` as a blanket condition when pages poll. Never use fixed delays to compensate for wrong selectors or unfired requests.

Use role/label locators for user interactions. When asserting Faces update IDs, use actual client IDs and avoid CSS `:` escaping issues by using attribute selectors such as `[id="booking:quotePanel"]`.

### 13.2. Collecting Evidence

When a test fails, save relevant evidence:

- Traces, screenshots, and JavaScript/Ajax callback errors.
- URL, HTTP method, source component, and execute/render sets of the relevant request.
- Status, content type, and response structure, especially error/redirect/update IDs.
- Correlation ID alongside state/event logs and service invocation counts in the test environment.

Cookies, ViewState, tokens, and form inputs may contain sensitive data. When saving shared artifacts, filter unnecessary fields instead of dumping entire raw payloads into reports. Evidence needs to pinpoint the failing boundary, not necessarily capture every byte of the request.

### 13.3. Common Configuration Errors

| Symptom | Where to Check |
|---|---|
| Button only works with Ajax disabled | JavaScript resources, detection headers, adapter config |
| New value never reaches service | Execute set, converter/validator, model update timing |
| Server errors out yet page stays silent | Render messages, target component, error callback |
| Response looks right yet DOM stays unchanged | Client ID, component wrapper, JavaScript errors |
| First Ajax works, second fails | ViewState, form action, execution URL after update |
| Button breaks after changing views | Resources/scripts and component reinitialization after view switch |
| Passes alone, fails in suite | Shared sessions, drafts, service stubs, static data |
| HTTP 200 yet unexpected UI | Login page, silent redirect, partial response with errors |

## 14. Practice Exercise and Completion Criteria

In a test application using Ajax/Faces, perform:

1. Verify the initial page loads required resources and has a working form.
2. Submit invalid data to test conversion, validation, and the message region.
3. Fix the data, resubmit, and prove the new result renders.
4. Perform another request to confirm view state remains usable.
5. Transition to the next step, return, and verify Ajax continues working.
6. Induce one service error and one controlled session/execution expiry.
7. If there is a final write step, confirm retries or duplicate submits produce no duplicate side effects.

Acceptance criteria:

- Tests reflect the UI technology actually in use; non-applicable parts document clear reasons.
- Evidence covers requests, responses, and DOM rather than status 200 alone.
- Validation failures block intended operations; valid inputs process cleanly.
- Partial updates preserve local inputs meant to be kept per contract.
- ViewState, sessions, and executions are exercised across a meaningful sequence of actions.
- Failures produce clear recovery outcomes and tests do not rely on real failing external services.
- Parts mocked or untested, such as concurrency or production repositories, are scoped accurately.

A useful Ajax/Faces test connects user actions to internal data and orchestration, then back to rendered output. That full chain of evidence proves a multi-step web journey keeps working after every partial UI update.
