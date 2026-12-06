# Testing Back, Refresh, Multiple Tabs, and Expired Sessions

A flow that works when a user clicks buttons sequentially will not necessarily work when they use Back, refresh the page, open two tabs, or return after the session has expired. These actions simultaneously affect browser history, HTTP requests, execution keys, snapshots, and business data.

This lesson belongs to the **Integration Testing** chapter of the **SPRING_WEB_FLOW** module. The goal is to test the full path from browser through Spring MVC to the flow executor and repository, verifying that the journey resumes or recovers cleanly without mixing forms or causing unintended side effects.

## 1. Outcomes That Must Be Checked Across Multiple Layers

A properly rendered page alone is not enough to declare a test passing. For every scenario, observe at least three layers:

| Layer | Inspection Question | Example |
| --- | --- | --- |
| Browser and HTTP | Which screen is shown, was there a redirect or re-sent POST? | Refreshing the review page only reloads displayed data |
| Flow and session | Which execution does the request use, and is the snapshot still valid? | Tab B does not mistakenly restore Tab A's form |
| Business | Were any persistent operations triggered? | Only one order exists for one processed confirm request |

A `200 OK` response could be a login page, a restarted flow page, or a normally rendered error page. Tests must assert meaningful content and concrete business outcomes.

After this lesson, you will be able to design a test matrix covering four action groups, build reproducible fixtures, and choose appropriately between server-side HTTP tests and real browser tests.

## 2. Model: Tabs, Sessions, Executions, and Snapshots

```mermaid
flowchart TD
    A[Tab A] --> S[Shared HTTP session]
    B[Tab B] --> S
    S --> E1[Execution 1]
    S --> E2[Execution 2]
    E1 --> H1[Snapshots of execution 1]
    E2 --> H2[Snapshots of execution 2]
    A --> K1[URL or form carrying execution key]
    B --> K2[URL or form carrying execution key]
```

Relationships to remember:

- Two tabs in the same browser profile normally share the application's session cookie.
- Two tabs can launch two independent executions inside the same session.
- Copying a URL containing an execution key into another tab can cause both tabs to act on the same execution, or the same snapshot point of that execution.
- Execution keys must be treated as runtime-issued values. Never increment numeric parts or infer new executions from string formatting.
- Browser page history and server-side snapshot history are two separate mechanisms.

With [SessionBindingConversationManager](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/conversation/impl/SessionBindingConversationManager.html), conversations are stored as session attributes. Do not apply conclusions about session data loss to custom repositories without checking their actual implementation.

Example URLs like `/checkout?execution=...` in this lesson merely illustrate application URL configuration. Tests must extract keys from the URLs, forms, or redirects actually returned by the application.

## 3. Lock Down Policy Before Writing Assertions

The framework supplies mechanisms, while the product decides the desired experience. Some flows allow editing prior steps; others require restarting after an irreversible milestone.

Example contract for an ordering journey:

| Action | Illustrative Policy | What Must Never Happen |
| --- | --- | --- |
| Back before confirm | Restores supported step and lets user continue | Creating orders or mixing data from another journey |
| Refresh on waiting screen | Re-displays screen in valid state | Re-executing unintended write operations |
| Open two new journeys in two tabs | Separate forms per execution | Tab B modifies Tab A's form |
| Open same execution URL in two tabs | Accepts or rejects stale request per chosen policy | Same business command executes twice |
| Session no longer usable | Recovery or login page per configuration | Auto-replaying old confirm POST |
| Execution or snapshot evicted | Defined message and continuation path | Redirect loops or stack traces shown to user |

Tests must not simultaneously accept "returns to old screen OR restarts OR shows error" just to avoid failures. For each deployment configuration, pick one clear expected outcome and assert that exact outcome.

## 4. Choosing the Right Testing Layer

| Layer | Best Suited to Test | Limitations |
| --- | --- | --- |
| Flow definition test | States, events, transitions, binding/validation per fixture | Does not reproduce real browser history or caching |
| MockMvc HTTP test | MVC mapping, handlers, mock sessions, requests with stale keys | Does not run a real browser or container timeouts |
| HTTP test against running server | Real cookies, redirects, container, and repository | Lacks real Back behavior, DOM, and JavaScript |
| Browser test | Back, Refresh, multiple tabs, forms, recovery UX | Needs extra probes to verify business side effects |

[MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc/overview.html) runs Spring MVC handling through `DispatcherServlet` with mock Servlet objects. To test Web Flow at this layer, test configuration must include the relevant flow handler mapping, handler adapter, executor, registry, and repository. A test loading only regular controllers will not cover flow paths automatically.

Use browser tests for real history behavior, while using server-side tests to precisely control stale requests, repository limits, and recovery errors.

## 5. Preparing Observable Fixtures

Use an illustrative journey:

```text
address --next--> review --next--> payment --confirm--> completed
                         <-- Browser Back --
```

Assume the application serves the flow at `/checkout?cartId=...` and provides:

- A form entering recipient name in `address`, saved into execution data.
- A `review` screen displaying submitted data.
- A `payment` screen with the final confirm button.
- Upon completion, navigation to an independently reloadable order confirmation page.
- A way to inspect recorded orders and payment commands in the test environment.

Markers like `screen-review` or `recipient-summary` in examples are stable test selectors, not Spring Web Flow APIs. URLs, button labels, and form structure must match the actual application contract.

### Data Must Be Isolated

Each test uses a distinct cart ID or request ID. When running in parallel, never rely on a global counter expecting it to reflect only the current test.

Probes can be test repository queries, a recording payment service stub, or an internal test API. Probes should read state actually persisted by the application, not just JavaScript variables on the page.

When using server-side test fixtures to manipulate sessions, identify the exact test session. Never invalidate all sessions just to speed up a single test case.

## 6. Back: Seeing the Old Page Does Not Prove the Snapshot Still Works

Browsers can re-display pages from cache or restore saved page state without immediately sending a new request. Thus, "click Back and see the form" does not fully verify whether the flow can continue.

A meaningful scenario:

1. Start the flow and enter data at `address`.
2. Submit the form to reach `review`; capture this step's URL if the app puts keys in URLs.
3. Advance to `payment`.
4. Click the browser's real Back button.
5. Check the screen and data against the supported snapshot.
6. Submit an event from the screen you returned to.
7. Verify the server handles that request per policy, and no order exists before final confirmation.

Never assume every field will always reflect the latest value typed in any tab. Restored data depends on which snapshot is referenced, how binding runs, and how the app manages objects. Tests must verify against the state stored at that specific history point.

### Transition History Policies

The [History API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/History.html) distinguishes preserving history, discarding history of the view being exited, and invalidating all prior history. Snippet from a `view-state`:

```xml
<transition on="next" to="payment" history="preserve" />
```

Or at a business milestone where the application wants to block going back to earlier steps:

```xml
<transition on="confirm" to="submitOrder" history="invalidate" />
```

`history="invalidate"` does not delete browser UI history and does not undo database transactions. It governs flow restoration history inside the runtime engine.

When testing a Back-blocking policy, test both reopening old URLs and submitting old forms. The UI might still render from cache, yet the server must handle follow-up requests according to the defined contract.

## 7. Refresh: Distinguishing GET Reloads from Re-Sent POSTs

Two actions are both called "Refresh" by users, yet mean very different things:

| Refresh Location | What to Observe |
| --- | --- |
| GET rendering a view-state | State, model, and view-rendering actions |
| POST without a redirect | Whether the browser resends the form and side effects |
| GET after POST–Redirect–GET | Whether the redirect decoupled display from the prior POST |
| Result page after flow completion | Whether it re-reads the created order or accidentally starts a new journey |

The [FlowExecutorBuilder API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/config/FlowExecutorBuilder.html) includes options to redirect on pause and redirect when staying in the same state. Do not assume every request—including validation failures or Ajax—follows the exact same redirect chain.

POST–Redirect–GET reduces accidental POST resubmissions when reloading after a redirect, yet does not guarantee idempotency on its own. An old URL, duplicate request, or second tab can still resubmit a business command.

### Required Assertions

For Refresh before final confirmation:

- Remains on the valid waiting screen per policy.
- Bound data remains intact.
- Count of persisted orders and payment charges has not increased.

For Refresh on the result page:

- Displays the same created order ID.
- Creates no additional order or charge.
- Does not navigate back to confirmation with the old command ready to fire again.

Actions that load data for views may re-execute on render; do not assert that every read service runs only once unless the contract demands it. Distinguish data reads from business write operations.

## 8. Browser Examples: Back and Refresh

Examples using Playwright Test with a configured `baseURL`. `goBack()` and `reload()` are documented in the [Page API](https://playwright.dev/docs/api/class-page). The code below is a learning sample, not executed against your application.

```typescript
import { test, expect, type Page } from '@playwright/test';

async function prepareReview(page: Page, cartId: string, recipient: string) {
  await page.goto(`/checkout?cartId=${encodeURIComponent(cartId)}`);
  await expect(page.getByTestId('screen-address')).toBeVisible();
  await page.getByLabel('Recipient Name').fill(recipient);
  await page.getByRole('button', { name: 'Continue', exact: true }).click();
  await expect(page.getByTestId('screen-review')).toBeVisible();
  await expect(page.getByTestId('recipient-summary')).toHaveText(recipient);
}

test('Back from payment to review can resume', async ({ page }) => {
  await prepareReview(page, 'CART-BACK-01', 'An Nguyen');

  await page.getByRole('button', { name: 'Continue', exact: true }).click();
  await expect(page.getByTestId('screen-payment')).toBeVisible();

  await page.goBack();
  await expect(page.getByTestId('screen-review')).toBeVisible();
  await expect(page.getByTestId('recipient-summary')).toHaveText('An Nguyen');

  // Submit request from the old page to verify server accepts that snapshot/key.
  await page.getByRole('button', { name: 'Continue', exact: true }).click();
  await expect(page.getByTestId('screen-payment')).toBeVisible();
});

test('Refresh on review preserves submitted data', async ({ page }) => {
  await prepareReview(page, 'CART-REFRESH-01', 'Binh Tran');

  await page.reload();
  await expect(page.getByTestId('screen-review')).toBeVisible();
  await expect(page.getByTestId('recipient-summary')).toHaveText('Binh Tran');
});
```

These two tests verify UI and continuation under a policy permitting Back. They should be paired with business assertions via the probe described earlier, such as:

```text
before actions: countOrders(cartId) == 0
after Back and sending next: countOrders(cartId) == 0
after Refresh review: countOrders(cartId) == 0
after successful confirm: countOrders(cartId) == 1
after Refresh result page: countOrders(cartId) == 1
```

If persistence happens asynchronously, probes must wait for conditions with bounded timeouts and reliable signals. Reading too early and seeing an unchanged count does not prove a background job won't create duplicate data later.

## 9. Multiple Tabs: Testing Two Independent Executions

To test two tabs in the same session, use two pages inside the same browser context. Two separate contexts mostly test independent browser sessions, failing to reproduce shared-session data leaks.

Playwright documents multiple pages per context under [Pages](https://playwright.dev/docs/pages). The example below reuses the `prepareReview` helper from the previous section:

```typescript
test('two fresh flows in same session do not mix forms', async ({ context }) => {
  const tabA = await context.newPage();
  const tabB = await context.newPage();

  try {
    await prepareReview(tabA, 'CART-TAB-A', 'Recipient A');
    await prepareReview(tabB, 'CART-TAB-B', 'Recipient B');

    await tabA.reload();
    await expect(tabA.getByTestId('screen-review')).toBeVisible();
    await expect(tabA.getByTestId('recipient-summary'))
      .toHaveText('Recipient A');

    await tabB.reload();
    await expect(tabB.getByTestId('screen-review')).toBeVisible();
    await expect(tabB.getByTestId('recipient-summary'))
      .toHaveText('Recipient B');
  } finally {
    await tabA.close();
    await tabB.close();
  }
});
```

Two visits to the start URL without an execution key must genuinely launch two separate journeys per app config. Some apps intentionally reuse an open flow; if so, adjust the fixture to use the app's documented new-launch mechanism.

To extend the test:

1. Complete Tab A, then verify Tab B can still continue.
2. Edit data in A, submit the form, then reload B and confirm B's data is unchanged.
3. Complete B and query orders by each cart ID to inspect saved data.

Bugs commonly exposed here include forms mistakenly stored directly in HTTP session attributes, mutable fields in singleton services, and a shared "current checkout" attribute across all of a user's executions.

## 10. Multiple Tabs: Two Copies of the Same Execution

This scenario is completely different from the previous section:

```text
Tab A reaches payment with URL containing execution key K.
Tab B opens that exact URL in the same session.
Tab A confirms successfully.
Tab B submits the form that is still open.
```

Never assume B automatically owns an independent execution just because it sits in a new tab. B may be holding a stale snapshot or referencing an ended execution.

Design at least two tests:

| Test | How It Is Driven | Business Expectation |
| --- | --- | --- |
| Sequential submit | A finishes first, then B submits | One stable business request never creates two outcomes |
| Overlapping submit | Both requests arrive near final processing | Meets idempotency rule or rejects conflict as documented |

In the sequential submit test, specify B's expected UI outcome: e.g., redirect to the created order page or display a "journey no longer available" page. Never treat both as simultaneously acceptable if the product specifies only one.

[FlowExecutionLock](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/FlowExecutionLock.html) guards concurrent access to a single execution per repository rules. It does not guarantee two different executions won't create two orders for the same business request, nor does it turn a replayed request into an exactly-once operation.

To test duplicate prevention, the business request identifier must stay stable across retries considered the same request. Generating a fresh key on every click turns two submits into two distinct commands and invalidates the test.

To reproduce contention reliably, use a synchronization point in a test service stub: pause request A right before the write step, let B reach the observable point, then release. Never rely on fast clicks or `sleep` to claim real race coverage.

## 11. Distinguishing Reasons for "Unable to Resume"

| Cause | Signal to Verify | Do Not Jump to Conclusions |
| --- | --- | --- |
| HTTP session expired or invalidated | Old session is no longer valid | Every key error is a session timeout |
| Execution ended or evicted from repository | Referenced execution no longer exists | The user must have logged out |
| Stale snapshot evicted | Execution may still exist, but older history point is gone | The entire session vanished |
| Malformed key or belongs to another session | Request cannot access target execution | Restoring data from URL alone is safe |
| Deserialization or storage recovery failure | Technical root cause needs investigation | This is just a normal idle timeout |

[NoSuchFlowExecutionException](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/NoSuchFlowExecutionException.html) indicates the execution was not found, e.g., already removed. [SnapshotNotFoundException](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/snapshot/SnapshotNotFoundException.html) indicates the snapshot was not found. Snapshot errors can appear in the cause chain of access/restoration failures depending on repository.

[FlowExecutionRestorationFailureException](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/FlowExecutionRestorationFailureException.html) describes inability to restore an execution. Do not assume every instance means the user waited too long; tests must separate causes where the application defines different policies.

## 12. Expired Sessions: Testing Consequences and Idle Timeouts Separately

There are two testing goals:

1. **Testing consequences of an invalid session:** deliberately invalidate the exact session, then submit a request from the old page.
2. **Testing real idle timeout:** let the container or session store expire the session per deployment config, then verify that behavior.

The first goal is faster and more stable for integration tests, yet does not prove container idle-timeout timers are configured properly.

Per the [HttpSession API](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSession.html), sessions support invalidation and inactive interval settings. In a server-side test harness, the idea may look like:

```java
// Snippet inside test infrastructure with access to the exact session's request.
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
```

For Jakarta Servlet apps, `HttpSession` lives in `jakarta.servlet.http`; legacy apps may use a different namespace. The snippet above is not a production endpoint to ship.

### Consequence Test Scenario

```text
Launch checkout and reach payment.
Confirm zero orders or charges exist for the test request.
Test harness invalidates the exact HTTP session on the server.
Keep the old page and form open in the browser.
User clicks confirm from the old page.
Verify the expected recovery/login page per config.
Confirm no new order or charge was created from the stale request.
Follow the continuation path and confirm no redirect loop occurs.
```

Do not call `page.reload()` or navigate back to the start page before submitting the old form when trying to reproduce a POST from an open screen: doing so might refresh keys/tokens and accidentally bypass the scenario under test.

In apps with Spring Security, invalidating the session can also wipe authentication and CSRF tokens. Filters may reject the request before it ever reaches the flow executor. End-to-end integration tests must include real filters and verify user experience; dedicated repository tests may need a different fixture to actually reach flow restoration errors.

### Clearing Cookies Is Not Server Session Expiration

`context.clearCookies()` drops browser-side cookies in the matching scope; it does not invalidate the session still stored on the server. This is a useful test for client-lost session cookies, yet must be named accurately. See the [BrowserContext API](https://playwright.dev/docs/api/class-browsercontext).

Likewise, never manipulate the browser's JavaScript clock to claim a server-side idle timeout happened. The two clocks and mechanisms are unrelated.

### Testing Real Timeouts

Use a test profile with an appropriately short timeout and keep the client genuinely idle. Check whether background requests, polling, heartbeats, or a second tab are touching the session and resetting its idle timer. Confirm the old session has truly expired before evaluating recovery.

With distributed sessions, eviction timing can depend on session store mechanics. Use bounded conditional polling suited to the deployment instead of a fixed sleep and guessing "it waited long enough."

## 13. Exhausting Execution and Snapshot Capacity

An old tab failing to resume while the user is still logged in is not necessarily a timeout. The repository may have evicted the execution or snapshot due to resource limits.

Example configuration for a small test profile:

```xml
<webflow:flow-executor id="flowExecutor" flow-registry="flowRegistry">
    <webflow:flow-execution-repository
            max-executions="2"
            max-execution-snapshots="3" />
</webflow:flow-executor>
```

This is a configuration snippet with the `webflow` namespace `http://www.springframework.org/schema/webflow-config`. The two numbers are illustrative choices, not production recommendations.

According to the [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/index.html), execution limits apply per session; exceeding them can evict the oldest execution, while snapshot limits govern how many history points are retained per execution.

Two separate test cases:

- Launch enough new journeys in the same session to exceed the execution limit, then return to the tab holding the oldest journey. Verify the recovery policy without conflating it with logout.
- Advance through enough history-saving steps to evict a recorded snapshot, then visit that historical URL. Also verify the current URL still works while the execution remains valid.

Counting pages or clicks does not always equal the number of snapshots created. If testing exact boundaries, gather evidence from the repository or test trace rather than assuming every click creates a new snapshot.

## 14. Recovery Policies and MVC Handler Integration

Applications can customize flow access error handling in the handler layer. The example below chooses a generic recovery page when an execution is not found, without claiming the cause is definitely session expiry:

```java
package example.checkout;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.webflow.core.FlowException;
import org.springframework.webflow.execution.repository.NoSuchFlowExecutionException;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;

public final class CheckoutFlowHandler extends AbstractFlowHandler {

    @Override
    public String getFlowId() {
        return "checkout";
    }

    @Override
    public String handleException(FlowException exception,
                                  HttpServletRequest request,
                                  HttpServletResponse response) {
        if (exception instanceof NoSuchFlowExecutionException) {
            return "contextRelative:/flow-unavailable";
        }
        return null;
    }
}
```

Register the handler in the application's MVC/Web Flow configuration and provide the destination view. That page can let users restart or look up saved results, per business contract. Never automatically replay the stale confirm POST when the user picks a recovery path.

Default framework behavior must also be recognized when writing tests: the [FlowHandlerAdapter API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/mvc/servlet/FlowHandlerAdapter.html) describes attempting to start a new execution when encountering `NoSuchFlowExecutionException` in its default handling. Thus, tests must not assume the framework automatically shows a fixed "session expired" page.

Other restoration errors do not necessarily hit the `instanceof` branch in the example. To handle evicted snapshots or specific root causes in the exception chain, add explicit policies and matching tests instead of catching everything and masking infrastructure bugs.

## 15. Minimal Regression Matrix

| Code | Precondition | Action | Key Assertions |
| --- | --- | --- | --- |
| B1 | Previous snapshot still retained | Back then submit next | Right screen, valid snapshot data, flow continues |
| B2 | History invalidated | Open/submit from old URL | Recovers per policy, no duplicate business writes |
| R1 | View waiting after GET | Refresh | Screen and data intact, no write side effects |
| R2 | Order created and redirected to result | Refresh result | Same order, no extra order/charge |
| T1 | Two fresh launches in same session | Edit and submit interleaved | Two forms and two outcomes do not cross-contaminate |
| T2 | Two tabs open same key | A finishes then B submits | One business result, B gets documented response |
| T3 | Two overlapping confirm requests | Synchronize at write boundary | Matches anti-duplicate/conflict rule |
| S1 | Old form still open | Invalidate session then POST | Right recovery/login, no new business write |
| S2 | Real session with short idle timeout | Stay idle until expired then submit | Real timeout and recovery both proven |
| E1 | Near execution limit | Open more journeys then return to old tab | No data mixing; lost execution handled properly |
| H1 | Old snapshot evicted | Open old URL | Lost history handled properly, active execution still works |

For Ajax-enabled apps, add response variants for async requests when sessions/executions expire. A full HTML page or standard redirect may need different frontend handling than a full-page load; tests must confirm end users actually reach the recovery screen.

## 16. Keeping Tests Stable and Results Explainable

Use conditional waits for targets like destination screens, form values, or order states with bounded timeouts. Avoid fixed `sleep` calls and never enable unbounded retries that mask a concurrency bug as an occasionally green test.

On failure, capture:

- URL, HTTP method, and redirect chain associated with the action.
- Safely handled session/execution correlation traces in the test environment.
- Active state or snapshot accessed, if test observability supports it.
- Page screenshots or browser traces at the failing step.
- Business records keyed by the test's isolated identifier.

Do not dump full cookies, tokens, or form payloads just for debugging convenience. Use correlation IDs and controlled fixtures to investigate the exact request.

Name tests after specific contracts, such as `backFromPaymentCanResumePreservedReview`, `refreshConfirmationDoesNotCreateSecondOrder`, and `stalePostAfterSessionInvalidationShowsRecovery`. Names like `testBackWorks` fail to state what is guaranteed.

## 17. Practice Exercise and Completion Criteria

Pick a flow with at least three view-states and one end-of-journey write operation:

1. Document the Back policy at each milestone, including after an irreversible step.
2. Identify whether Refresh at each step is GET or POST and what may re-run on render.
3. Write two multi-tab tests: two new executions and two tabs sharing one key.
4. Test the consequences of an invalidated session, plus a separate case for real timeout.
5. Lower repository limits in a test profile to test evicted executions/snapshots.
6. Add probes verifying the count and contents of business outcomes.

Complete when test cases assert concrete expectations, data never leaks across executions, stale requests are handled controllably, and business side effects never duplicate outside contract.

## 18. Self-Check Questions

**Why is seeing the review page after Back insufficient?**

Because the browser may serve the old page from cache. You must submit the follow-up request from that page to test server-side restoration.

**Are two different tabs always two flow executions?**

No. The second tab might open the URL of an existing execution. You must distinguish how flows are launched and which keys are sent.

**Does refreshing after a redirect prove duplicate orders cannot occur?**

No. It tests only one reload path. Replayed requests, two tabs, and business-layer contention still need separate tests.

**Does invalidating a session prove idle timeout is configured properly?**

No. It tests the consequences of an invalid session; real timers and session expiration need a dedicated case.

**Why can an old tab fail to resume while the user is still logged in?**

The execution or snapshot may have ended, had its history invalidated, or been evicted due to repository limits while the authentication session stayed alive.

## 19. Reference Documentation

- [Spring Web Flow — History](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/History.html): view-state history policies.
- [Spring Web Flow — FlowExecutorBuilder](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/config/FlowExecutorBuilder.html): redirects on pause and execution/snapshot storage limits.
- [Spring Web Flow — FlowHandlerAdapter](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/mvc/servlet/FlowHandlerAdapter.html): flow processing in Servlet MVC integration.
- [Spring Framework — MockMvc Overview](https://docs.spring.io/spring-framework/reference/testing/mockmvc/overview.html): scope of server-side HTTP testing without a live server.
- [Jakarta Servlet — HttpSession](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSession.html): session lifecycle, invalidation, and timeouts.
- [Playwright — Pages](https://playwright.dev/docs/pages): multiple tabs inside one browser context.
- [Playwright — Page API](https://playwright.dev/docs/api/class-page): Back navigation and reload.

Examples must be adjusted for your project's versions of Spring Web Flow, Spring Framework, Servlet API, and Playwright. `current` links follow currently published docs; verify against your exact deployed version.
