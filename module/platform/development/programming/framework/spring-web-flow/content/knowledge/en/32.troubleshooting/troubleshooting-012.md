# Reproducing Bugs with a Minimal Flow and Deterministic Request Sequence

"Sometimes navigating back to the previous step loses data" is not an actionable bug report. You need to know which execution is running, which requests were sent, which events were received, what the data held before and after the transition, and under what exact conditions the failure occurs.

In the **Troubleshooting** chapter of the **SPRING_WEB_FLOW** module, this lesson shows how to distill a failure in a multi-step web journey into a minimal flow and a replayable sequence of requests. The goal is to isolate the root cause across states, events, transitions, binding, scopes, or the Spring MVC integration layer using observable evidence.

The running example tracks a user's display name vanishing when clicking a Back button from the review screen. Code snippets are an example suite for learners to build in a test project; they are not reported runs against a specific production app.

## 1. Rewrite the Symptom as a Testable Contract

A useful bug report states inputs, action sequence, and the exact divergence between expected and actual behavior.

| Element | Concrete Example |
| --- | --- |
| Initial state | Fresh session, no existing `repro` flow execution |
| Test input | `displayName=Lan` |
| Action sequence | Start flow → enter name → Next → Back |
| Expected | Return to `details`, name is still `Lan` |
| Failure to reproduce | Return to `details`, name becomes an empty string |
| Intermediate checkpoint | At `review`, name is still `Lan` |
| Scope | Clicking the form button emitting event `back`, not the browser Back button |

The intermediate checkpoint matters greatly. If the name is already blank at `review`, investigate binding or the `details -> review` transition. If the name is intact at `review` and disappears after the `back` event, the search space narrows sharply.

Clearly distinguish actions that look similar in the UI:

- A form Back button fires an event and runs a new transition.
- The browser Back button may reopen a cached URL or older snapshot.
- Refreshing may re-render a view or replay a request depending on redirects and browser behavior.
- Opening a URL without an execution key starts a fresh execution.

Never lump all four under a single "go back" step. Each can follow a completely different execution path.

## 2. Choose the Smallest Flow That Still Preserves the Failure Mechanism

A minimal diagnostic flow must preserve the **triggering condition**, not merely a few similarly named states.

For data lost upon going back, start with:

```mermaid
stateDiagram-v2
    [*] --> details
    details --> review: next, bind displayName
    review --> details: back
    review --> done: finish
    done --> [*]
```

What to preserve in this example:

- A model persisted inside the execution.
- Two `view-state` steps and the `next`, `back` events.
- Binding of the `displayName` field.
- The suspected action on state entry.
- Real Spring MVC/Web Flow wiring, session, and redirects between requests.

What can be temporarily simplified while the bug still reproduces:

- Complex JSP/templates replaced with plain-text diagnostic views.
- Data-lookup services replaced with deterministic stubs.
- Multi-field models trimmed down to a DTO carrying only the relevant field.
- Unvisited navigation branches collapsed into one direct path.

If removing a piece makes the bug vanish, restore that piece and narrow elsewhere. For instance, if the failure happens only with validation, keep the validator; if it happens only across a subflow, keep the subflow input/output boundary. Never strip away the triggering mechanism and declare the app bug-free.

## 3. Pin Down Conditions That Can Alter the Outcome

Before replaying, record enough context for another engineer to recreate identical conditions:

| Condition Group | Details to Fix or Record |
| --- | --- |
| Runtime | Compatible Java, Spring Framework, Spring Web Flow, and Servlet API versions |
| Configuration | Active profile, registry, executor, view resolver, redirects, snapshot limits |
| Session | Fresh or existing session; same or different session across requests |
| User | Principal, roles, and tenant if relevant to the bug |
| Inputs | Parameter names, values, content type, event, locale, and encoding |
| External data | Fixtures, drafts, data versions, stubbed service responses |
| Time | Clock, timeouts, and expiration timestamps if time-dependent |
| Concurrency | Request count, node count, and ordering controlled via barriers/latches |

In the main example, use dummy input `Lan`, one fresh session, non-Ajax requests, and sequential steps. No database or network service is included because neither is needed to reproduce a flow action wiping data.

A deterministic sequential sequence does not prove concurrent behavior. If the original bug involves double-clicks or a two-tab race, add a test variant controlling concurrent scheduling. Replace `sleep` with explicit synchronization points whenever one request must pause before an operation.

## 4. Build the Model and a Flow with an Intentional Bug

Illustrative layout:

```text
src/test/java/example/repro/
├── Draft.java
├── ReproWebConfig.java
└── ReproRequestSequenceTest.java

src/test/resources/flows/repro/
└── repro.xml
```

Java examples use text blocks and records, targeting Java 17+. The project needs mutually compatible Web Flow, Spring MVC, Spring Test, JUnit Jupiter, and Servlet API dependencies. This layout is for a standalone reproduction harness, not a suggestion to copy your entire production app into tests.

### 4.1. Small DTO with Getters/Setters and Serialization Support

Contents of `Draft.java`:

```java
package example.repro;

import java.io.Serializable;

public class Draft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String displayName = "";

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

This object holds no services, requests, or open resources. Tracking a single property across requests stays clean without noise from a large object graph.

### 4.2. Two-Step Flow with an Action Clearing Data on Re-Entering `details`

Contents of `flows/repro/repro.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="details">

    <var name="draft" class="example.repro.Draft"/>

    <view-state id="details" view="details" model="draft">
        <binder>
            <binding property="displayName"/>
        </binder>

        <on-entry>
            <!-- Intentional bug: clears displayName every time details is entered. -->
            <set name="flowScope.draft.displayName" value="''"/>
        </on-entry>

        <transition on="next" to="review" validate="false"/>
    </view-state>

    <view-state id="review" view="review" model="draft">
        <transition on="back" to="details" bind="false" validate="false"/>
        <transition on="finish" to="done" bind="false" validate="false"/>
    </view-state>

    <end-state id="done"/>
</flow>
```

`draft` is declared at the flow level. In this example, data was not misplaced into `requestScope`; the culprit wiping the name is the `<set>` inside `on-entry`.

Setting `validate="false"` on `next` isolates binding from validation. `back` disables binding since it receives no edited fields. If your real bug involves validation or binding while navigating back, preserve those mechanisms rather than copying this isolation setup verbatim.

Element ordering such as `binder`, `on-entry`, and `transition` must conform to Web Flow's XML schema. See the [Spring Web Flow language schema](https://raw.githubusercontent.com/spring-projects/spring-webflow/main/spring-webflow/src/main/resources/org/springframework/webflow/engine/model/builder/xml/spring-webflow.xsd).

## 5. Keep MVC Integration, Swap Rendering for an Observable Plain-Text View

Replace JSP with a view outputting three lines of text:

```text
view=review
execution=<actual-key>
displayName=Lan
```

This view inspects the model reaching the render layer without HTML, JavaScript, or template engine noise. It is strictly for a reproduction harness using dummy data; never expose execution keys and form data on a public diagnostic page.

Contents of `ReproWebConfig.java`:

```java
package example.repro;

import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.ViewResolver;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;
import org.springframework.webflow.config.FlowBuilderServicesBuilder;
import org.springframework.webflow.config.FlowDefinitionRegistryBuilder;
import org.springframework.webflow.config.FlowExecutorBuilder;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.builder.MvcViewFactoryCreator;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
@EnableWebMvc
public class ReproWebConfig {

    @Bean
    public ViewResolver diagnosticViews() {
        return (viewName, locale) -> {
            if (!viewName.equals("details") && !viewName.equals("review")) {
                return null;
            }
            return (model, request, response) -> {
                Draft draft = (Draft) model.get("draft");
                Object executionKey = model.get("flowExecutionKey");

                response.setContentType("text/plain;charset=UTF-8");
                response.getWriter().printf(
                        "view=%s%nexecution=%s%ndisplayName=%s%n",
                        viewName, executionKey, draft.getDisplayName());
            };
        };
    }

    @Bean
    public FlowBuilderServices flowBuilderServices(
            @Qualifier("diagnosticViews") ViewResolver diagnosticViews) {
        MvcViewFactoryCreator views = new MvcViewFactoryCreator();
        views.setViewResolvers(List.of(diagnosticViews));
        views.setUseSpringBeanBinding(true);

        return new FlowBuilderServicesBuilder()
                .setViewFactoryCreator(views)
                .build();
    }

    @Bean
    public FlowDefinitionRegistry flowRegistry(
            ApplicationContext context, FlowBuilderServices services) {

        return new FlowDefinitionRegistryBuilder(context, services)
                .addFlowLocation("classpath:/flows/repro/repro.xml", "repro")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor(FlowDefinitionRegistry flowRegistry) {
        return new FlowExecutorBuilder(flowRegistry)
                .setAlwaysRedirectOnPause(true)
                .setMaxFlowExecutions(2)
                .setMaxFlowExecutionSnapshots(10)
                .build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping(FlowDefinitionRegistry registry) {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setOrder(-1);
        mapping.setFlowRegistry(registry);
        return mapping;
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter(FlowExecutor flowExecutor) {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor);
        return adapter;
    }
}
```

Key wiring links to keep aligned:

- The registry registers the XML under ID `repro`.
- The handler mapping matches paths corresponding to the registered ID.
- The adapter uses the executor holding the harness's repository/executions.
- Builder services use the MVC view factory and diagnostic view resolver.

These configuration APIs are documented in [FlowDefinitionRegistryBuilder](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/config/FlowDefinitionRegistryBuilder.html), [FlowBuilderServicesBuilder](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/config/FlowBuilderServicesBuilder.html), and [FlowHandlerMapping](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/mvc/servlet/FlowHandlerMapping.html).

`MvcViewFactoryCreator` supports `ViewResolver` chains and Spring `BeanWrapper`-based binding. This preserves Web Flow processing while replacing rendering with minimal text views. See [MvcViewFactoryCreator API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/mvc/builder/MvcViewFactoryCreator.html). The plain-text view still fulfills the model-rendering role of a [Spring MVC View](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/servlet/View.html).

This stripped-down config loads no security filters, databases, or application JavaScript. Use it only to narrow down bugs that still reproduce without those layers. If the symptom involves a login redirect, HTTP 403, or real UI behavior, keep the relevant layer in your reproduction variant.

## 6. Specify the Request Sequence with Variables, Never Hardcoded Execution Keys

With the redirect configuration above and a fresh session `S`, the expected sequence is:

| Step | Request | Payload / Context | Observation to Verify |
| --- | --- | --- | --- |
| R1 | `GET /repro` | Session `S`, no execution yet | Redirect to URL containing key `K0` |
| R2 | `GET` URL from R1 | Same session `S` | View `details`, empty name, current rendered key |
| R3 | `POST /repro` | Key from R2, `_eventId=next`, `displayName=Lan` | Redirect to next view |
| R4 | `GET` URL from R3 | Same session `S` | View `review`, name `Lan`, current key |
| R5 | `POST /repro` | Key from R4, `_eventId=back` | Redirect back to input step |
| R6 | `GET` URL from R5 | Same session `S` | View `details`; buggy flow prints empty name |

`K0`, `K1`, and `K2` are merely symbolic labels. Never assert specific key strings or snapshot numbers. On every replay, extract the URL and key dynamically from the preceding response.

Distinguish two parameter names:

- `execution`: under default URL handling, identifies which execution to resume.
- `_eventId`: specifies the event sent from an MVC view, such as `next` or `back`.

Web Flow also supports button parameter names like `_eventId_next`. You do not need to send both styles in one reproduction request. If your application customizes the URL handler or event parameter name, record and use that exact setup. See MVC integration and event signaling in the [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/).

A deterministic request sequence preserves causal links: same session, key from the exact prior step, exact event name, and exact parameter payload. It does not need to reproduce server-generated tokens verbatim.

## 7. Automate Replay with `MockMvc`

Use `webAppContextSetup(...)` to run through the full MVC/Web Flow application context. `standaloneSetup(...)` initializes only a single controller and lacks the handler mapping, adapter, and executor needed here. See the [MockMvc Setup Guide](https://docs.spring.io/spring-framework/reference/testing/mockmvc/hamcrest/setup.html).

Contents of `ReproRequestSequenceTest.java`:

```java
package example.repro;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.io.StringReader;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Properties;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.context.junit.jupiter.web.SpringJUnitWebConfig;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

@SpringJUnitWebConfig(ReproWebConfig.class)
class ReproRequestSequenceTest {

    @Autowired WebApplicationContext context;

    private MockMvc mvc;
    private MockHttpSession session;

    @BeforeEach
    void createFreshClient() {
        mvc = MockMvcBuilders.webAppContextSetup(context).build();
        session = new MockHttpSession(context.getServletContext());
    }

    @Test
    void displayNameSurvivesExplicitBackEvent() throws Exception {
        MvcResult launch = mvc.perform(get("/repro").session(session))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        Rendered details = renderRedirect(launch, "details");
        assertEquals("", details.displayName());

        MvcResult next = mvc.perform(post("/repro")
                        .session(session)
                        .param("execution", details.executionKey())
                        .param("_eventId", "next")
                        .param("displayName", "Lan"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        Rendered review = renderRedirect(next, "review");
        assertEquals("Lan", review.displayName());

        MvcResult back = mvc.perform(post("/repro")
                        .session(session)
                        .param("execution", review.executionKey())
                        .param("_eventId", "back"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        Rendered returned = renderRedirect(back, "details");

        // The buggy XML is expected to fail on this assertion.
        assertEquals("Lan", returned.displayName());
    }

    private Rendered renderRedirect(MvcResult redirect, String expectedView)
            throws Exception {

        String target = redirect.getResponse().getRedirectedUrl();
        assertNotNull(target);
        URI uri = URI.create(target);
        assertEquals("/repro", uri.getPath());

        MvcResult rendered = mvc.perform(get(uri).session(session))
                .andExpect(status().isOk())
                .andReturn();

        Properties body = new Properties();
        body.load(new StringReader(rendered.getResponse()
                .getContentAsString(StandardCharsets.UTF_8)));

        assertEquals(expectedView, body.getProperty("view"));

        String key = body.getProperty("execution");
        assertNotNull(key);
        assertFalse(key.isBlank());
        assertNotEquals("null", key);

        String displayName = body.getProperty("displayName");
        assertNotNull(displayName);
        return new Rendered(key, displayName);
    }

    private record Rendered(String executionKey, String displayName) {}
}
```

The test reuses one `MockHttpSession` across the sequence and never hardcodes an execution key. The diagnostic view reads the key from the model exposed by Web Flow's MVC layer; see how `flowExecutionKey` and `flowExecutionUrl` are exposed in the [AbstractMvcView source](https://raw.githubusercontent.com/spring-projects/spring-webflow/main/spring-webflow/src/main/java/org/springframework/webflow/mvc/view/AbstractMvcView.java).

The helper follows one expected redirect and asserts the target path stays `/repro`. An unexpected redirect to a login page or a redirect loop must fail the test early; never blindly chase redirects until happening upon HTTP 200.

With the buggy XML, the final assertion expects `Lan` and observes an empty string. Keep the assertion enforcing the intended contract so it becomes a regression test once fixed—never change the expected value to `""` to hide the symptom.

## 8. Read the Evidence Before Concluding a Root Cause

From the sequence above, build an observation table:

| Checkpoint | Value in Failing Run | Valid Inference |
| --- | --- | --- |
| R2, initial `details` | Empty name | Matches starting fixture |
| R3, outgoing payload | `displayName=Lan` | Client sent the right field name and value |
| R4, `review` | Name is `Lan` | Binding and carrying data to `review` succeeded on this run |
| R5, event | `back`, valid key from `review` | Exercised the Back transition, not browser Back on an old snapshot |
| R6, `details` | Empty name | Data changed during the return transition or upon entering/rendering `details` |

This table does not prove every factor holds across all environments; it narrows down hypotheses within this controlled reproduction. For example, seeing the name at `review` does not prove production cluster session replication works.

Remaining hypotheses require discriminating checks:

| Hypothesis | Useful Check |
| --- | --- |
| Binding never captured the name | Inspect payload and model at `review` before going back |
| Session lost between requests | Verify continuous session/cookie and execution resumption |
| Re-entering `details` runs a reset action | Remove only the reset statement, keeping all other requests identical |
| View merely displays stale text | Compare model values in plain-text view against real template |
| Restored an older snapshot by mistake | Log key lineage; separate `back` event from historical URLs |
| Service reload overwrites form data | Stub service responses and trace the exact model assignment point |

In the illustrative failure, `on-entry` directly assigns an empty string when transitioning back to `details`. That is initialization placed in the wrong lifecycle hook, without needing to suspect the binder or session storage.

A `view-state` has entry actions and render actions. Render actions can run before rendering the view, including on refreshes. Therefore, also inspect `on-render` if the symptom accompanies page refreshes. See the [ViewState API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/ViewState.html).

## 9. Confirm Root Cause with a Minimal Single Change

In our example, the DTO already initializes `displayName` to an empty string on construction. The minimal experimental fix is removing the reset from `details`:

```xml
<view-state id="details" view="details" model="draft">
    <binder>
        <binding property="displayName"/>
    </binder>
    <transition on="next" to="review" validate="false"/>
</view-state>
```

Keep events, payloads, session, request count, and assertions unchanged. If complex initialization must run once at journey start, place it at the flow level or in a dedicated initialization state traversed intentionally—avoid re-running it every time an input screen is entered.

Causality verification sequence in the reproduction suite:

1. With reset present: fixed sequence fails the preserved-name assertion.
2. With reset removed: identical sequence passes the preserved-name assertion.
3. With reset restored alone: identical sequence fails with cleared data again.

This is a verification procedure for applying the lesson, not a claim that those executions were run during writing. If behavior stays unchanged, the hypothesis is disproven; look for another write point.

After fixing, test from a fresh execution/session so you do not resume an execution built from an old definition or stale history. If dev flow-reloading or caching is enabled, note how the updated XML is reloaded.

Also exercise at least one `details -> review -> details -> review` loop to confirm data survives and remains editable. Only then reintroduce simplified layers—one at a time—to confirm the fix resolves the original symptom in full context.

## 10. Observe Just Enough While Preserving Error Boundaries

A structured diagnostic record might look like:

```text
case=back-clears-name
step=R5
requestId=req-05
flowId=repro
stateBefore=review
event=back
executionAlias=K1
sessionAlias=S
expectedNextState=details
```

`executionAlias` and `sessionAlias` are reproduction labels, not an endorsement to log raw cookies or tokens. With production data, log only necessary fields, mask PII, and bound debug scopes.

Useful observation checkpoints:

- Before request handling: method, route, event, parameter names, and session continuity.
- After binding: relevant field values and conversion/validation errors.
- During state transition: prior/next state and executed actions.
- Before rendering: final model handed to the view.
- On exceptions: exception class, cause chain, and first application frame.

Logs never replace assertions. A test should fail at the first broken contract rather than running onward and forcing readers to hunt through thousands of debug lines.

When requests fail before reaching the flow due to wrong mappings, auth, CSRF, or filters, reproduce at the HTTP request layer. When the bug lives purely inside actions/transitions independent of MVC, add a flow execution test to shorten feedback loops. Never switch test layers in a way that skips the exact layer where the bug occurs.

## 11. Variants That Must Preserve the Original Mechanism

| Original Failure Group | What Must Stay in the Minimal Flow / Sequence |
| --- | --- |
| Binding or conversion | `model`, `<binder>`, converters, and exact raw request parameters |
| Validation | Validator, failing input, event, and stay-in-view branch |
| Data loss across subflow | Input/output mappings, source/target scopes, and subflow outcome |
| Flow inheritance | Parent model, registered IDs, and merged elements causing divergence |
| Expired execution | Execution age, session/repository, and matching clock/TTL policy |
| Browser Back | Real historical URL/key and snapshot/history policy |
| Duplicate writes on confirm | Transactional service, committed rows, and business idempotency key |
| Concurrency bug | Multiple requests/connections and controllable synchronization points |
| Failure after new deploy | Old and new definition/model versions paired with an old execution |
| JavaScript or partial rendering bug | Real view, Ajax requests, and relevant client behavior |

In security variants, supply a valid principal and CSRF token when targeting flow logic. When testing a security rejection itself, keep the rejected request intact. Never treat an unexpected HTTP 403 as evidence that the flow processed your event.

In time-based variants, a fixed `Clock` helps only components that actually consult it. If session timeout is still governed by the container or an external store, control or record that time source directly.

In write-operation variants, never infinitely replay a confirmation request with side effects without an isolated test fixture and idempotency contract. Observable outcomes must include committed records and recovery behavior, not just the flow's final state.

## 12. Reproduction Package and Practice Exercise

A self-contained reproduction package should include:

- Runtime/dependency versions and the command to run the single target test.
- Minimal flow XML plus any essential parent/subflow models.
- Small DTO and deterministic service stubs with fixed test data.
- Request sequence or automated test extracting tokens dynamically from responses.
- Initial state, expected state, and first observed divergence.
- One minimal change validating the root-cause hypothesis.
- Explicitly documented exclusions and layers still needing verification in the real app.

### Practice Exercise

1. Build the two-step flow with the reset action from Section 4 and the diagnostic view from Section 5.
2. Replay all six requests using a fresh session, recording `displayName` at `details`, `review`, and `details` the second time.
3. Verify the final assertion enforces the intended contract rather than asserting cleared data.
4. Remove only the reset action, reload the flow, and replay the exact sequence.
5. Add another edit changing the name to `Mai`, advancing to `review`, and returning to verify post-fix editing.
6. Write a separate test variant simulating browser Back or a historical URL; do not mix it into the `back` event test.
7. Reintroduce real templates or services one step at a time whenever they were involved in the original failure.

### Completion Criteria

- Another engineer can reproduce without guessing steps or copying stale tokens.
- The sequence preserves session, keys, events, and payloads across each step.
- Evidence pinpoints where data first diverges rather than only capturing the final screen.
- The minimal flow preserves the original application's failure mechanism.
- The fix is evaluated using the exact same assertions and request sequence.
- Conclusions stay strictly within the layers actually exercised by the tests.

A minimal flow and deterministic request sequence turn vague symptoms into an experiment with explicit inputs, states, and outcomes. From there you can fix the data lifecycle or navigation cleanly, keep the regression test, and verify the complete journey without scattering ad-hoc workarounds into controllers.
