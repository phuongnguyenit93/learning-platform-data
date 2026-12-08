# Evaluating a Design Through a Concrete Change

A structure can look tidy, feature many interfaces, and follow naming conventions, yet that alone does not prove it is easy to change. A more practical test is posing **a concrete change request**, tracing affected places, and seeing whether the design helps or hinders implementing that request.

In the **CODE_QUALITY_FUNDAMENTALS** module, code quality relates to whether code is **reliable, understandable, and easy to change**. Under the topic **Structure and Dependencies**, the key question is: **"When a concrete requirement arrives, which responsibilities must we edit, why, and can we verify the change safely?"**

This lesson uses a running scenario in a retail application: **adding an SMS channel to an order confirmation notification system** that previously supported only email. From there, we evaluate cohesion, coupling, dependency direction, behavior discoverability, change scope, and testing cost.

## 1. Starting from a Requirement with Verifiable Criteria

Suppose the system currently confirms orders and sends email to customers. Product introduces a new requirement:

> After an order is successfully confirmed, send a notification via **email or SMS** according to the customer's preference. If the notification service fails, the confirmed order must not silently revert to a prior state. Delivery failures must be recorded so they can be retried safely.

This requirement contains at least four distinct parts:

| Part of Requirement | What Must Be Specified | Who Should Bear Primary Responsibility? |
| --- | --- | --- |
| **Order confirmation** | When is an order eligible to move to CONFIRMED? | Order domain / business logic. |
| **Channel selection** | Did the customer choose email or SMS? What is the default when unset? | Notification preference policy and data. |
| **Sending notification** | How is payload sent through each provider? | Adapters for email/SMS. |
| **Error handling** | If sending fails, what happens to order state and retry mechanics? | Orchestration flow, event persistence, and delivery worker. |

To evaluate the design fairly, first establish the **invariants**:

- An order is confirmed only when confirmation rules and data persistence succeed.
- Notifications are sent to the right recipient via an authorized channel.
- SMS provider errors must not turn into "invalid order" errors.
- A retry request must not cause duplicate side effects beyond accepted policy.
- Processing paths must be observable enough to diagnose root causes during incidents.

Without clear contracts for these situations, adding interfaces does not automatically make the system better. **Design quality is meaningful only when measured against desired behavior.**

## 2. Initial Design: Direct Coupling to Email

A minimal initial version might look like:

~~~java
final class OrderService {
    private final OrderRepository orders;
    private final EmailClient emailClient;

    OrderService(OrderRepository orders, EmailClient emailClient) {
        this.orders = orders;
        this.emailClient = emailClient;
    }

    void confirm(String orderId, String email) {
        orders.markConfirmed(orderId);
        emailClient.send(email, "Your order " + orderId + " is confirmed");
    }
}
~~~

In this example, **OrderRepository** and **EmailClient** are assumed to exist; the code only illustrates dependency structure.

Direct dependency diagram:

~~~mermaid
flowchart LR
    C["OrderController"] --> S["OrderService"]
    S --> R["OrderRepository"]
    S --> E["EmailClient"]
    E --> P["Email provider"]
~~~

This design is simple enough to understand when only one email channel exists. Yet once SMS is added, decisions begin piling up inside OrderService:

- How do we determine which channel the customer selected?
- For SMS, where do we fetch the verified phone number?
- Does the service need to know the SMS provider's API and specific errors?
- If email succeeds while order update fails—or vice versa—how does the system recover?
- Who owns retries and duplicate-send prevention?

Adding all of this through **if** branches straight inside OrderService easily turns an order use case into a container for both **confirmation rules** and **notification delivery details**.

Note: the initial code also lacked safety when one operation succeeded and the other failed. That was a **pre-existing design gap**, and the new requirement exposes it.

## 3. Evaluating Design Through a Change Impact Map

Before editing, draw a **change impact map**: parts with a legitimate reason to change versus parts that ought not to know about SMS at all.

| Component | Likely Needs Editing? | Reason |
| --- | :---: | --- |
| Customer channel preference data | Yes | Must represent EMAIL/SMS values and handle existing records. |
| UI/API to update channel preference | Yes, if unsupported | Users need a way to pick and confirm contact info. |
| Notification message content | Possibly | SMS has length limits and formatting distinct from email. |
| SMS provider integration adapter | Yes | This is the new capability. |
| Channel config, dependencies, and monitoring | Yes | Need provider settings, failure tracking, and operations. |
| Order confirmation rules | Usually no | CONFIRMED eligibility does not change just because a notification channel was added. |
| Core order data persistence | Usually no | No new requirements on order states or structure. |
| Pricing, tax, and inventory rules | No under this requirement | They do not decide confirmation delivery channels. |

This table is a **hypothetical analysis of a learning scenario**, not measurements from a specific repository. In a real system, other parts might still need edits because of existing data constraints or coupling.

If adding SMS forces edits to **PriceCalculator**, **StockService**, and unrelated order rules, that signals dependencies have spread too far. Conversely, updating customer preferences and delivery config is a reasonable scope.

### Change Propagation Path

A helpful sequence of questions:

1. **Origin:** where does the requirement introduce new behavior?
2. **Decision owner:** who decides channel, content, and sending conditions?
3. **Technical impact site:** which contracts or adapters need updating?
4. **Contract consumers:** which callers must update signatures or data?
5. **Stopping point:** where does change propagation halt?

Good design creates a **sensible stopping boundary**. Changing the SMS provider may edit the SMS adapter, yet should not edit order confirmation rules while the notification contract holds.

## 4. Why Change Scope Reflects Design Quality

Key dimensions to evaluate:

| Property | When Design Supports Change Well | Signs to Re-examine |
| --- | --- | --- |
| **Cohesion** | Each component focuses on one group of related responsibilities. | OrderService both decides order state, drives SMS APIs, and formats emails. |
| **Coupling** | A component knows just enough of the contracts it consumes. | Business logic directly imports data types from the SMS vendor SDK. |
| **Dependency direction** | Stable rules depend on fitting contracts; technical details depend on or implement them. | Swapping the SMS library forces editing the order-confirmation use case. |
| **Change amplification** | A new requirement hits a clear, justifiable set of places. | Multiple wrapper layers must be edited just to thread one parameter. |
| **Behavior discoverability** | Easy to find where channels are picked, messages sent, and errors handled. | Decisions scatter across controllers, entities, helpers, and interceptors. |
| **Testability** | Rules can be verified independently of network and providers. | Every business test must call live email/SMS services. |
| **Observability** | Failures carry clear error codes, context, and owners. | Delivery errors are swallowed or misreported as order confirmation errors. |

**Judge by the reasons for change**, rather than simply counting files: a sensible change may rightly touch multiple focused classes (API, data, adapter, tests). Fewer files is not always better if it forces mixing unrelated concerns into one class.

## 5. Two Approaches and Their Trade-offs

### Approach A — Keep Logic in One Service

If the product is very small, supports only email and SMS, uses stable providers, and has no further expansion needs, an explicit branch may suffice:

~~~java
void sendConfirmation(Channel channel, String destination, String message) {
    if (channel == Channel.EMAIL) {
        emailClient.send(destination, message);
    } else if (channel == Channel.SMS) {
        smsClient.send(destination, message);
    } else {
        throw new IllegalArgumentException("Unsupported channel");
    }
}
~~~

Pros: fewer components and easy to trace for two choices. Cons: the service depends directly on both clients, knows delivery details, and likely changes whenever a channel is added. Exception handling for each provider must also be defined.

This approach is **not automatically wrong**. It can be sensible when complexity is low, dependencies are adequately isolated, and handling does not pull in unrelated responsibilities.

### Approach B — Separate Sending Contract and Per-Channel Adapters

When providers differ in SDKs, authentication, error semantics, and change cadence, a stable sending contract helps:

~~~mermaid
flowchart LR
    O["Order confirmation"] --> X["Notification outbox"]
    X --> W["Notification worker"]
    W --> D["ConfirmationRouter"]
    D --> A["EmailSender adapter"]
    D --> B["SmsSender adapter"]
    A --> E["Email provider"]
    B --> S["SMS provider"]
~~~

In this design, the confirmation use case only records a notification request; a worker dispatches it; the router picks an adapter; each adapter handles vendor specifics. Boundaries need **clear contracts and responsibilities**. Avoid extra manager, facade, or handler layers if they merely forward calls verbatim.

Using an **outbox** here illustrates the need to preserve delivery intent if the system fails after confirming an order. For real safety, saving order state and the outbox record must occur inside **one suitable storage transaction**, the worker needs claim/retry mechanics, and providers may not support exactly-once delivery. These are substantive decisions to weigh against required reliability.

### Situational Comparison

| Criterion | A: Direct Branching | B: Contract + Adapters |
| --- | --- | --- |
| **Initial component count** | Few. | More. |
| **Adding a third channel** | Typically edits orchestrator branch and adds client. | Adds adapter and registers channel; router can remain unchanged. |
| **Swapping SMS SDK** | May touch service if SDK lives there. | Mostly isolated to SMS adapter. |
| **Testing channel selection** | Can mock both clients in service. | Tests routing with tiny fake senders; tests adapters separately. |
| **Side effects and vendor errors** | Easily mixed with order handling if kept in same service. | Clear place to handle and monitor delivery. |
| **Over-abstraction risk** | Lower initially. | Present if shared contract tries to hide critical differences. |

**Never choose Approach B just for more interfaces.** Choose it when requirements genuinely demand change isolation, independent testing, and resilience; choose A when it preserves behavior at lower cognitive cost.

## 6. Java 17 Example: A Notification Routing Contract

Below is a **self-contained example** showing how routing rules are separated from email/SMS SDKs. Real adapters implement the same Sender interface while handling their own endpoints, auth, and errors.

~~~java
import java.util.Map;
import java.util.Objects;

public final class ConfirmationRouter {
    public enum Channel {
        EMAIL, SMS
    }

    public record Message(
            String orderId,
            String destination,
            String text) {
        public Message {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(destination, "destination");
            Objects.requireNonNull(text, "text");
        }
    }

    @FunctionalInterface
    public interface Sender {
        void send(Message message);
    }

    private final Map<Channel, Sender> senders;

    public ConfirmationRouter(Map<Channel, Sender> senders) {
        // Immutable copy so configuration cannot be mutated silently outside.
        this.senders = Map.copyOf(Objects.requireNonNull(senders));
    }

    public void send(Channel channel, Message message) {
        Objects.requireNonNull(channel, "channel");
        Objects.requireNonNull(message, "message");

        Sender sender = senders.get(channel);
        if (sender == null) {
            throw new IllegalStateException(
                    "Notification channel not configured: " + channel);
        }
        sender.send(message);
    }
}
~~~

Wiring occurs in the **composition root** (dependency configuration point):

~~~java
ConfirmationRouter.Sender emailSender = message -> {
    // Real email adapter calls the email provider.
    System.out.println("EMAIL: " + message.destination());
};

ConfirmationRouter.Sender smsSender = message -> {
    // Real SMS adapter calls the SMS provider.
    System.out.println("SMS: " + message.destination());
};

ConfirmationRouter router = new ConfirmationRouter(Map.of(
        ConfirmationRouter.Channel.EMAIL, emailSender,
        ConfirmationRouter.Channel.SMS, smsSender));

router.send(
        ConfirmationRouter.Channel.SMS,
        new ConfirmationRouter.Message(
                "order-42", "+84900000000", "Order 42 confirmed"));
~~~

In the wiring snippet, **System.out.println** merely stands in for external integration. Never use it as a real delivery mechanism. The router needs no knowledge of whether email uses SMTP, HTTP, or an SDK; it knows only the **Sender contract**.

Evaluate the next change: if adding **PUSH**, we must add the channel representation, PUSH adapter, and configuration registration. The router's Sender lookup logic itself needs no new `if` branches. However, user preference APIs and storage models may still need updating depending on contracts: **change is localized, not eliminated**.

### What Not to Hide Inside a Shared Interface

Email and SMS have differing requirements:

- Email has email addresses, subjects, HTML, and attachments.
- SMS has phone numbers, length limits, and carrier-specific constraints.
- Delivery timing, user consent, and retry policies may differ.

A simple shared Message can suffice to teach routing, yet real systems should clarify **recipient addressing**, **per-channel content**, **validation**, and **vendor policies**. If an interface forces every adapter to accept dozens of irrelevant fields, the abstraction is hiding meaningful differences.

## 7. Verifying with Tests: Where Are Failures Caught and Do Changes Spread?

Separating adapters pays off when routing can be verified independently of the network. JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ConfirmationRouterTest {
    @Test
    void smsSelectionInvokesOnlySmsSender() {
        AtomicInteger emailCalls = new AtomicInteger();
        AtomicInteger smsCalls = new AtomicInteger();

        ConfirmationRouter router = new ConfirmationRouter(Map.of(
                ConfirmationRouter.Channel.EMAIL,
                message -> emailCalls.incrementAndGet(),
                ConfirmationRouter.Channel.SMS,
                message -> smsCalls.incrementAndGet()));

        router.send(
                ConfirmationRouter.Channel.SMS,
                new ConfirmationRouter.Message(
                        "order-42", "+84900000000", "Confirmed"));

        assertEquals(0, emailCalls.get());
        assertEquals(1, smsCalls.get());
    }

    @Test
    void missingConfigurationFailsClearly() {
        ConfirmationRouter router = new ConfirmationRouter(Map.of());

        var failure = assertThrows(IllegalStateException.class,
                () -> router.send(
                        ConfirmationRouter.Channel.SMS,
                        new ConfirmationRouter.Message(
                                "order-42", "+84900000000", "Confirmed")));

        assertTrue(failure.getMessage().contains("SMS"));
    }
}
~~~

These two tests only verify the **routing contract**: the right sender is invoked and missing configuration is clearly reported. They **do not prove** the message reached a phone, validate phone numbers, or guarantee safe retries. Those require adapter tests, external-sandbox integration tests, and outbox/worker flow tests per requirements.

For moving from email-only to SMS support, build a test matrix:

| Case | Required Evidence |
| --- | --- |
| Customer chooses email | Routes to email adapter; valid recipient email/content. |
| Customer chooses SMS | Routes to SMS adapter; valid recipient number/content. |
| No channel set on legacy data | Applies confirmed requirement default; no guessing. |
| Unsupported channel or missing config | Fails meaningfully without misrouting to another channel. |
| SMS provider times out | Outcome recorded as indeterminate; retried per safe policy. |
| Worker processes same event again | No duplicate side effects beyond accepted tolerance; verify idempotency or reconciliation. |
| Send fails after order is confirmed | Order status preserved; failure signaled for follow-up. |
| Customer has not consented to selected channel | Blocks delivery and responds per defined policy. |

### Do Not Confuse "Many Tests" with "Change-Friendly Design"

If an order test must construct SMS vendor request objects, infrastructure dependencies have likely leaked into business logic. If router tests can use tiny fake senders, the boundary helps **verify routing behavior in isolation**.

Still, never create interfaces purely to mock: sometimes a class with plain dependency injection is already testable enough. Architectural value must be justified by **responsibilities and actual change**.

## 8. Transaction and Reliability Issues Exposed by Adding SMS

A channel change can expose pre-existing gaps:

~~~java
// Illustration of risk of lost notifications.
orders.markConfirmed(orderId);
smsSender.send(message);
~~~

If the first line succeeds yet the process crashes before the second line, the order is confirmed with no notification. If sending occurs before updating the order, customers may receive confirmation for an unconfirmed order.

A suitable solution for reliable delivery is a **transactional outbox**:

~~~text
Inside the same data-store transaction:
  1. Update order status to CONFIRMED
  2. Insert notification-to-send record into outbox
  3. Commit

Outside the transaction:
  4. Worker reads unsent records, selects adapter
  5. Executes delivery and records outcome
  6. Bounded retries, failure monitoring
~~~

This closes the gap between committing the order and recording **delivery intent**, when the same database supports appropriate transactions. It **does not guarantee exactly-once delivery on its own**: the worker might send successfully and crash before marking completion. You need provider idempotency keys (if supported), deduplication, or reconciliation matching business expectations.

Design takeaway: new requirements can reveal boundaries that **truly need to exist**. Adding an outbox is a bigger change than adding an interface, yet is justified when failure handling must be reliable.

## 9. Evaluating Coupling via Dependency Direction

Should a change in the SMS SDK force edits to order confirmation logic?

If **OrderService** directly imports classes from the SMS SDK, the dependency path is:

~~~mermaid
flowchart LR
    A["Order business logic"] --> B["SMS SDK"]
    B --> C["SMS provider"]
~~~

When switching providers, technical changes can spill into business logic.

With appropriate boundaries:

~~~mermaid
flowchart LR
    A["Notification workflow"] --> I["Sender contract"]
    B["SMS adapter"] -. "implements" .-> I
    B --> C["SMS SDK"]
    C --> D["SMS provider"]
~~~

Business logic and orchestration depend on a **stable contract**, while adapters handle volatile details. This relates to **Dependency Inversion**: high-level logic is not bound to concrete technical implementations, and detail components implement the defined contract.

Do not apply this mechanically to every class. A contract has value only if it describes capabilities consumers genuinely need. An interface packed with dozens of SMS-specific methods forcing the email adapter to stub unused methods indicates an improper abstraction boundary.

## 10. Evaluating Through a Change: A Practical Workflow

To evaluate an existing design, choose **one representative change** and follow this process:

1. **Write the requirement as observable behavior.** Who acts? What are inputs, outcomes, limits, and failure cases?
2. **List invariants.** What must absolutely remain true before, during, and after the change?
3. **Trace current paths.** From entry point to rules, persistence, external dependencies, and responses.
4. **Predict blast radius.** Write down components that ought to change and why. Then compare against actual edits.
5. **Assess boundaries.** Does each class have a clear responsibility? Do dependencies cross fitting contracts?
6. **Make a minimal testable change.** Prefer editing the behavior owner; avoid duplicating rules.
7. **Verify.** Test success, failure, side effects, data compatibility, and deployment scenarios.
8. **Re-read the diff.** Can reviewers immediately tell what changed and why, or must they wade through unrelated files?

A sound evaluation produces an evidence-backed conclusion: **which changes spread needlessly, which boundaries protect stable parts, and where refactoring will reduce future risk**.

### Review Checklist Table

| Evaluation Question | Evidence to Present |
| --- | --- |
| "Does editing SMS touch order confirmation logic?" | Diff, call graph, imported dependency types. |
| "Where must edits happen to swap SMS providers?" | SDK sites, adapter, configuration, and contract tests. |
| "Does adding PUSH edit every service?" | Routing table and adapter registration point. |
| "Do send failures affect order status?" | Transaction boundary, outbox, and failure tests. |
| "Does it break legacy data?" | Defaulting rules, migration, and compatibility tests. |
| "Are there too many indirection classes?" | Pass-through classes, justification for existence, and hidden behavior. |

## 11. Reading Metrics Properly

Signals can be observed, yet never treat them as absolute quality scores:

- **Files changed:** Useful for seeing scope, though multiple properly scoped files can be better than one giant file.
- **Modules depending on a class:** Suggests blast radius when that class changes; check whether they depend on a stable contract or concrete details.
- **Rule duplication count:** A policy copied in multiple places risks incomplete edits; syntactically similar expressions may not share business semantics.
- **Pass-through layers:** Too many layers adding no responsibility increase navigation cost; some layers exist for transactions or API compatibility.
- **Test coverage:** Helps spot unexecuted paths, yet proves nothing about correctness without assertions and failure cases.
- **Review/fix time:** Can reflect understandability, though also influenced by team experience and codebase familiarity.

Instead of relying on a single number, combine **evidence from diffs, dependency paths, tests, and real behavior**.

## 12. Three Mistakes When Evaluating Design via a Change

### Mistake 1 — Counting Classes Without Examining Responsibilities

"After refactoring there are three classes instead of six, so it must be better" lacks evidence. Cramming authorization, SMS sending, and SQL into OrderController reduces class count while mixing responsibilities.

**Better approach:** explain why each boundary is kept or removed, and verify whether parts can change independently.

### Mistake 2 — Demanding Every Change Edit Only One File

Adding SMS **rightly** touches configuration, an adapter, tests, and potentially customer preference data. Trying to cram everything into one file can make code cryptic or break class contracts.

**Better approach:** distinguish **changes required by responsibility** from **changes spreading solely due to wrong dependencies**.

### Mistake 3 — Treating One Happy-Path Run as Enough

Sending one SMS successfully does not prove the system handles timeouts, duplicates, missing config, unconsented users, or process crashes after order confirmation.

**Better approach:** use a behavior and invariant matrix as criteria; evaluate failure paths and operational resilience too.

## 13. Practice Exercises

### Exercise A — Adding a PUSH Channel

The system already supports email and SMS via ConfirmationRouter. Product asks to add PUSH for mobile app users.

**Question:** Which parts should change and which should stay unchanged?

**Hint:** Add channel representation, PUSH adapter, configuration, device token/consent data, channel-appropriate content, and tests. Order confirmation rules, pricing, and inventory should stay unchanged if their business rules did not change.

### Exercise B — A Class Doing Too Much

**OrderService** currently holds methods: confirmOrder, calculateTax, sendEmail, sendSms, buildSmsPayload, saveOrderToDatabase, and refundPayment.

**Question:** Using the "add PUSH" requirement, where do you see signs of low cohesion?

**Hint:** The class holds order rules, tax, persistence, payments, and vendor details together. Responsibilities that change for different reasons are bundled. Draw boundaries around real behavior, rather than mechanically turning every method into a new class.

### Exercise C — One Interface for All Operations

A NotificationProvider interface has a dozen email-heavy methods (sendHtmlEmail, attachFile, setReplyTo) and one sendSms method. Every implementation must implement all methods.

**Question:** What happens when adding PUSH?

**Hint:** The shared interface becomes bloated, forcing adapters to know unrelated capabilities. Define contracts around genuinely shared capabilities or split meaningful channel-specific contracts.

### Exercise D — Unresponsive SMS Provider

An order is recorded as CONFIRMED. A worker sends SMS and hits a timeout; the user clicks confirm again.

**Question:** What must a sound design make explicit before retrying?

**Hint:** Distinguish order confirmation status from delivery outcome; record delivery requests, identifier keys, processing states, and deduplication policy. A timeout does not prove the recipient never received the message.

---

**Key Takeaway:** Evaluating structure and dependencies is most convincing when anchored in **a concrete change**. Observe which components the change touches, whether unrelated responsibilities get hit, which boundaries preserve stable contracts, and how tests prove behavior remains right. Good design does not promise every change is small; it **routes changes to the right place, limits unintended impact, and makes outcomes easy to verify**.
