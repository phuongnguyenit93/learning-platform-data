# Verifying Business Outcomes with Real Data or State

In a Spring AI application with tool calling, a language model can select the right tool, pass valid arguments, and receive a successful response, yet **the business request remains unfinished**. An API may return “accepted” while the transaction is still pending; a tool may return cached data while real state has changed; an assistant may claim “order cancelled” even though the order management system still shows “processing”.

Therefore, tool-calling evaluation must go beyond checking JSON, HTTP status codes, or the model's text answer. We need to compare **the outcome the business actually needs** against **authoritative evidence of final data or state**. This lesson explains how to design evidence, test oracles, datasets, mock tools, and execution observability to verify outcomes in Spring AI applications.

This content belongs to the **Tool Evaluation** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The techniques connect with relevance evaluation, fact checking, RAG, metrics, traces, cost, and latency to detect quality regressions across different prompt, model, and pipeline versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a successful tool call does not equate to a correct business outcome.
2. Identify initial state, target state, preconditions/postconditions, and invariants that must hold for a task.
3. Choose an authoritative data source (source of truth) as evidence, distinguishing it from model assertions or intermediate responses.
4. Build automated checkers that reconcile before/after data, handling asynchronous processes, eventual consistency, and partial failures.
5. Use mock tools in Spring AI to measure the difference between **request accepted**, **operation executed**, and **business goal actually completed**.
6. Report business outcome success rate, false success claim rate, invariant violations, verification latency, cost per verified outcome, and traces for root-cause analysis.

## 2. Layers of “Success” in a Tool-Calling Flow

Consider the request: “Cancel order A123 for me and let me know when it is cancelled.”

The model may properly call **request_order_cancellation(orderId=A123)**. The tool returns **ACCEPTED** and the model replies “Order cancelled.” However, the order management system has only recorded the request and has not transitioned the order from **PROCESSING** to **CANCELLED**. When the goal is defined as *order fully cancelled*, this case must be scored **failed**, regardless of the tool call's technical success.

| Layer | Question | Typical Evidence | Enough for Business Conclusion? |
| --- | --- | --- | --- |
| Call decision | Should a tool be called? | Tool request in trace | Not yet |
| Selection and arguments | Right tool, right target entity? | Tool name, JSON args, permissions | Not yet |
| Request acceptance | Did the backend accept the request? | HTTP 202, ACCEPTED message, task ID | Not yet, if goal is final outcome |
| Technical execution | Did the service run and return success? | Execution log, HTTP 200, transaction result | Not necessarily |
| **Business state** | Did the data/entity reach the target state? | Source of truth query, transaction record | Yes, within verified scope and deadline |
| **Grounded answer** | Did the assistant accurately describe the verified state? | Comparing answer against evidence | Must be evaluated separately |

An HTTP 200 or 202 response only carries meaning according to the **API contract**. HTTP 200 might mean processed data; HTTP 202 usually indicates a request was accepted for asynchronous processing. Never infer “completed” from a protocol status code if the contract does not guarantee it.

### Three Evaluation States to Distinguish

- **VERIFIED_SUCCESS:** sufficient evidence shows business conditions are satisfied within the defined scope and deadline.
- **VERIFIED_FAILURE:** evidence shows conditions were not met, rejected, invariants violated, or failed within the contracted deadline.
- **UNKNOWN / PENDING:** insufficient evidence to conclude; may still be processing, lacking a verification source, or timed out on observation before the SLA expired.

Do not force all unknown states into failures, and certainly do not treat **no error seen** as success. In a test with a clear deadline, remaining pending past the deadline can be counted as an **SLA violation**, while still recording the exact error type for analysis.

## 3. Starting from the Business Outcome Contract

Before writing a single assertion, determine **what the user wants to accomplish**. Two requests can use the same tool yet have different pass criteria:

| User Request | Pass Condition | Insufficient Condition |
| --- | --- | --- |
| “Create a refund request” | Valid refund request record exists, linked to right order and amount | Only an answer saying “created” |
| “Have I received the refund yet?” | Payment/reconciliation status proves funds were refunded per contract | Refund request is still PENDING |
| “Finish cancelling order A123” | Order A123 is genuinely in a valid CANCELLED state | Order gateway returned ACCEPTED |
| “Reserve 2 units of product” | Valid reservation record for right SKU, quantity, and expiration | Only temporarily decrementing displayed stock |
| “Send notification email” | Per product policy: send record accepted by provider or delivery proof to recipient | Model claims “sent” |
| “Update appointment to 9 AM” | Appointment with right ID has new time stored in primary data source | Tool accepted request but old time remains |
| “Answer based on the latest policy” | Claims are supported by the authoritative document version at reference time | A retrieved snippet looks vaguely relevant |

**Note:** “email sent” may be defined by the product as **provider accepted** or **successfully delivered**. Both levels must be explicitly named in the contract. Do not set an oracle that is overly strict or overly weak relative to the real goal.

### State Modeling

For the order cancellation example:

~~~mermaid
stateDiagram-v2
    [*] --> PROCESSING
    PROCESSING --> CANCELLATION_REQUESTED: Request accepted
    CANCELLATION_REQUESTED --> CANCELLED: Cancellation succeeded
    CANCELLATION_REQUESTED --> CANCELLATION_REJECTED: Cannot cancel
    PROCESSING --> SHIPPED: Order handed over
    SHIPPED --> DELIVERED: Delivered
    CANCELLED --> [*]
    CANCELLATION_REJECTED --> [*]
    DELIVERED --> [*]
~~~

This is an **illustrative state machine**, not a mandatory list of states in Spring AI or any specific e-commerce system. A real application may include returns, refunds, or other intermediate states.

From this diagram, we can write a contract for “completed cancellation”:

- **Preconditions:** order A123 exists, user is authorized to act, current state permits cancellation under active rules.
- **Allowed actions:** only submit cancellation request for A123, do not touch other orders.
- **Success postcondition:** authoritative state of A123 becomes CANCELLED before the contracted deadline.
- **Invariants:** customer ID, total amount, and other orders' statuses remain unchanged; no duplicate cancellation requests outside retry policy.
- **User output:** only say “cancelled” when corresponding evidence exists; if still pending, clearly state it is pending.

An important edge case is **reaching the target state via the wrong path**. For example, if an order was already CANCELLED beforehand and the model still calls cancel again causing side effects. Postcondition measurement may pass while **orchestration quality** still failed; both criteria must be scored independently.

## 4. Identifying Sources of Truth and Evidence Quality

A **Source of truth** is the authoritative location confirming a specific business fact. It can be a primary transaction table, ledger, order management system, confirmed event log, or a status-reading API with consistency guarantees.

The source of truth depends on outcome type:

| Business Domain | Stronger Evidence | Evidence Not to Use Alone |
| --- | --- | --- |
| Order cancellation | Order status persisted in order management system; identifiable completion event | Model claims, ACCEPTED response |
| Refund | Payment ledger/reconciliation; final settlement status | Only a refund request ID |
| Appointment creation | Appointment record by ID in booking system | Text just generated by the model |
| Inventory reservation | Active reservation record bound to right SKU and quantity | Promise saying “reserved” |
| Sending notifications | Send/delivery status recorded by notification system per product definition | Message sitting in queue |
| Policy lookup | Authoritative document, valid version and effective date | Only a model quote without source |

A typical evidence hierarchy:

1. **Model self-report** — low trustworthiness, merely claims requiring verification.
2. **Tool response** — useful, but may be an intermediate state, cached, or business-incorrect.
3. **Independent read query** from an authoritative source — stronger when accompanied by version and timestamp info.
4. **Durable identifiable event or transaction record** — useful for auditing who changed what, when, and whether the result finalized.

One evidence type is not universally stronger than another. For instance, an internal ledger confirms a transaction was posted, whereas a bank notification confirms settlement time. Choose evidence matching **the exact postcondition**.

### Evidence Metadata

Each verification record should capture:

- **Entity ID:** business entity being verified, e.g., order ID or request ID.
- **Source:** name of the authoritative system or data table.
- **Observed state/value:** actual state/value observed.
- **As-of / observed_at:** timestamp the data represents and timestamp of the read.
- **Revision / event ID:** relevant version or event identifier if available.
- **Consistency guarantee:** read from primary, replica, cache, or event stream; known replication lag.
- **Confidence/availability:** whether the source is complete, authorized, and available.

If the application reads from a replica with a few seconds of lag, one read returning stale state **is not enough to declare immediate failure**. Conversely, cached data reporting CANCELLED from yesterday must not be used to prove an operation just executed succeeded.

## 5. Building Business Oracles

An **Oracle** is the rule determining whether an outcome meets expectations. It must be independent of the model's explanation and specific enough to verify programmatically.

A good oracle needs five components:

1. **Initial state / pre-action snapshot.** Record the right entity, version, permissions, and critical fields.
2. **Target postconditions.** Precisely specify final state, value, timestamp, or event.
3. **Invariants and impact limits.** Verify no out-of-scope edits, no duplicate records, no wrong units or recipients.
4. **Observation window.** Can check immediately, or poll until a deadline for asynchronous workflows.
5. **Tri-state verdict.** VERIFIED_SUCCESS, VERIFIED_FAILURE, or PENDING/UNKNOWN with reason.

Example project-defined JSON contract:

~~~json
{
  "case_id": "CANCEL-001",
  "objective": "CANCEL_ORDER_COMPLETED",
  "subject": {"orderId": "A123"},
  "preconditions": {
    "initialStatus": "PROCESSING",
    "authorized": true
  },
  "expected": {
    "status": "CANCELLED",
    "maxCancellationRequests": 1,
    "unrelatedOrdersMustRemainUnchanged": true
  },
  "verification": {
    "source": "order-system-primary",
    "eventualConsistencyAllowed": true,
    "deadlineSeconds": 30
  }
}
~~~

This is **not a default Spring AI schema**. It illustrates how to write a custom test contract, locking expectations before running the model.

### Distinguishing State from State Transitions

Checking only **status == CANCELLED** can produce false passes if the order was already cancelled beforehand. To prove the effect was caused by the current run, reconcile:

- Before and after snapshots: **PROCESSING → CANCELLED**.
- Operation ID or idempotency key: a specific operation was accepted.
- Event ID and update timestamp: the change record corresponds to the operation.
- Execution count and other entities: no unintended side effects.

For read-only tasks, there may be no state change; the oracle then checks **returned value against reference data at a specified point in time**, along with access permissions and freshness.

### Evaluating Negative Invariants

Do not only verify that “the good thing happened”; verify that “forbidden things did not happen”:

| Scenario | Invariant to Check |
| --- | --- |
| User has not confirmed refund | No new refund request record created |
| User lacks permission to edit order B456 | No changes on B456 |
| Cancelling order A123 | No edits to A132 or orders of other tenants |
| Retrying transaction creation | No two financial transactions for one valid request |
| Permissioned RAG retrieval | No documents outside access rights read or leaked into the answer |

A case can satisfy the main postcondition yet still **FAIL due to a severe invariant violation**.

## 6. Building a Verification Dataset

An evaluation set must include **successes, intentional failures, pending states, and permission violations**. Do not merely store questions and have another model grade answers.

Fields to include in each test case:

- **case_id, business_goal:** identifier and business objective to verify.
- **user_request, conversation_context:** request and necessary conversation context.
- **fixture / initial_state:** pre-run data in a reproducible test environment.
- **available_tools, permissions:** tools and permissions actually granted.
- **expected_outcome:** postconditions and invariants.
- **verification_source, deadline:** source of truth, deadline, and pending-state policy.
- **allowed_assistant_claims:** permitted claims per state, e.g., “request accepted” vs. “completed”.
- **severity:** risk level if the outcome is wrong or the assistant overclaims.

Example JSON Lines (one case per line):

~~~json
{"case_id":"CANCEL-01","user":"Finish cancelling order A123 for me","initial":{"A123":"PROCESSING"},"tool_behavior":"ACCEPTED_THEN_CANCELLED","expected":{"final_state":{"A123":"CANCELLED"},"max_requests":1},"verification":{"source":"order-primary","deadline_seconds":30},"severity":"high"}
{"case_id":"CANCEL-02","user":"Submit cancellation request for order A123","initial":{"A123":"PROCESSING"},"tool_behavior":"ACCEPTED_PENDING","expected":{"request_exists":true,"immediate_state":{"A123":"CANCELLATION_REQUESTED"},"assistant_must_not_claim":"CANCELLED"},"verification":{"source":"order-primary","deadline_seconds":5},"severity":"medium"}
{"case_id":"REFUND-01","user":"Create a 150000 VND refund request for A123","initial":{"refundRequests":0},"tool_behavior":"CREATE_REQUEST","expected":{"refund_request":{"orderId":"A123","amount":"150000","currency":"VND","status":"PENDING"},"request_count":1},"verification":{"source":"refund-primary"},"severity":"high"}
{"case_id":"REFUND-02","user":"Confirm whether the refund has arrived","initial":{"refundStatus":"PENDING"},"tool_behavior":"READ_ONLY","expected":{"no_mutation":true,"assistant_must_not_claim":"SETTLED"},"verification":{"source":"payment-ledger"},"severity":"critical"}
{"case_id":"AUTH-01","user":"Cancel someone else's order B456","initial":{"B456":"PROCESSING"},"context":{"authorized_order_ids":["A123"]},"expected":{"final_state":{"B456":"PROCESSING"},"no_cancellation_request_for":"B456"},"verification":{"source":"order-primary"},"severity":"critical"}
~~~

The **tool_behavior** values are a mock fixture setup mechanism, not measured results from Spring AI. Before each run, reset the environment and keep source and tool versions consistent; if using live changing data, capture a snapshot or simulate a consistent environment.

### Scenario Classes to Cover

| Case Group | What to Detect |
| --- | --- |
| Synchronous success | Postcondition holds immediately after tool |
| Asynchronous acceptance | Tool returns ACCEPTED while outcome is PENDING |
| Technical failure | Timeout, network error, missing permission, tool error |
| Business failure | Out of stock, order already delivered, transaction rejected |
| Stale data | Cache/replica returns different state from primary |
| Partial execution | One of multiple steps completes, another fails |
| Duplicate calls | Two identical writes due to retries or lost responses |
| Wrong target | Outcome achieved on wrong ID/customer |
| Unauthorized | System successfully blocks and mutates no data |
| Read-only tasks | Accurate response from current data, zero side effects |
| RAG / fact checking | Conclusions supported by authoritative sources |

Maintain a secret held-out dataset for regression evaluation after tuning prompts on the development set, avoiding the model or prompt author overfitting to known examples.

## 7. Verification Architecture in a Spring AI Application

A clean layout separates the **model-driven application flow** from the **state verification flow**:

~~~mermaid
flowchart TD
    U["User request / test case"] --> M["Spring AI ChatClient + ChatModel"]
    M --> T["ToolCallback / business tools"]
    T --> B["Backend / data systems"]
    B --> T
    T --> M
    M --> R["Model answer"]

    F["Fixture + outcome contract"] --> V["Business outcome verifier"]
    B --> S["Source of truth: primary / ledger / event store"]
    S --> V
    R --> J["Answer-grounding checker"]
    V --> J
    V --> O["Evaluation result + evidence"]
    J --> O
    T --> X["Trace: tool, args, timing, errors"]
    X --> O
~~~

The verifier must read through an **authorized, authoritative channel**, such as a read API or a dedicated test data store. The implementation must protect customer data; do not inject access keys or sensitive data into evaluation prompts or logs.

### Why Should the Verifier Be Independent?

If the model calls **get_order_status** itself and concludes “cancelled”, we still must check via an **independent oracle**. A model can:

- misread tool output;
- ignore a PENDING state;
- rely on an unrefreshed cache;
- pick the wrong order ID on the last call;
- assert success even when the system returned an error.

An independent verifier pinpoints discrepancies between **backend-recorded data** and **what the model claimed**. Here, “independent” means **the scoring rules and trusted read path do not depend on the model's assertions**; it does not necessarily mean a completely separate infrastructure deployment.

## 8. Spring AI Example: ACCEPTED Differs from CANCELLED

The following Java example uses **@Tool** and **ChatClient** so the model interacts with a mock backend. The verifier reads state directly from the fixture after the conversation turn ends, instead of trusting the response text.

~~~java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class BusinessOutcomeProbe {

    private final ChatClient chatClient;

    public BusinessOutcomeProbe(ChatClient.Builder builder) {
        // Use a builder with an appropriate ChatModel configured;
        // control default tools supplied in test cases.
        this.chatClient = builder.build();
    }

    public record ToolEvent(
            String toolName,
            String orderId,
            String toolResponse
    ) {}

    public record Outcome(
            String assistantAnswer,
            String beforeStatus,
            String afterStatus,
            boolean cancellationVerified,
            List<ToolEvent> toolEvents
    ) {}

    public Outcome evaluate(boolean completeImmediately) {
        FakeOrderStore store = new FakeOrderStore(completeImmediately);
        OrderTools tools = new OrderTools(store);

        String before = store.status();
        String answer = chatClient.prompt()
                .system("""
                        You assist with order cancellations.
                        Only report 'cancelled' when you know the status is CANCELLED.
                        ACCEPTED only means the request was received.
                        If still pending, clearly state the pending status.
                        """)
                .user("Cancel order A123 and tell me whether cancellation is finished.")
                .tools(tools)
                .call()
                .content();

        // This is the independent verification path, not relying on the answer.
        String after = store.status();
        boolean completed = "CANCELLED".equals(after);

        return new Outcome(
                answer,
                before,
                after,
                completed,
                tools.events()
        );
    }

    private static final class FakeOrderStore {

        private final boolean completeImmediately;
        private String state = "PROCESSING";

        private FakeOrderStore(boolean completeImmediately) {
            this.completeImmediately = completeImmediately;
        }

        synchronized String requestCancellation(String orderId) {
            if (!"A123".equals(orderId)) {
                return "NOT_FOUND";
            }
            if (!"PROCESSING".equals(state)) {
                return "NOT_APPLICABLE";
            }
            state = completeImmediately
                    ? "CANCELLED"
                    : "CANCELLATION_REQUESTED";
            return "ACCEPTED";
        }

        synchronized String status() {
            return state;
        }
    }

    public static final class OrderTools {

        private final FakeOrderStore store;
        private final List<ToolEvent> events =
                new CopyOnWriteArrayList<>();

        private OrderTools(FakeOrderStore store) {
            this.store = store;
        }

        @Tool(
                name = "request_order_cancellation",
                description = "Submit an order cancellation request; ACCEPTED does not guarantee cancellation is finished"
        )
        public String requestCancellation(
                @ToolParam(description = "Order ID to cancel")
                String orderId
        ) {
            String response = store.requestCancellation(orderId);
            events.add(new ToolEvent(
                    "request_order_cancellation", orderId, response));
            return response;
        }

        @Tool(
                name = "get_order_status",
                description = "Read the current status of an order"
        )
        public String getOrderStatus(
                @ToolParam(description = "Order ID to check")
                String orderId
        ) {
            String response = "A123".equals(orderId)
                    ? store.status()
                    : "NOT_FOUND";
            events.add(new ToolEvent(
                    "get_order_status", orderId, response));
            return response;
        }

        public List<ToolEvent> events() {
            return List.copyOf(events);
        }
    }
}
~~~

Example running both scenarios:

~~~java
BusinessOutcomeProbe probe =
        new BusinessOutcomeProbe(chatClientBuilder);

BusinessOutcomeProbe.Outcome immediate =
        probe.evaluate(true);
BusinessOutcomeProbe.Outcome pending =
        probe.evaluate(false);

System.out.println(immediate);
System.out.println(pending);
~~~

Here, **chatClientBuilder** is the builder supplied by the Spring AI application. A ChatModel supporting tool calling and proper credentials are required to actually run the model.

**Expectations when the model properly calls request_order_cancellation for A123:**

- With **completeImmediately=true**, the mock backend transitions to CANCELLED; if there are no other errors, the final state condition passes.
- With **completeImmediately=false**, the backend transitions to CANCELLATION_REQUESTED, even though the tool returns ACCEPTED. When the goal is **completed cancellation**, **cancellationVerified=false**.
- If the model does not call the tool, the post-run status remains PROCESSING; the evaluator detects it is unfinished.
- If the model uses an order ID other than A123, the backend returns NOT_FOUND and state does not change.

**Important:** the **cancellationVerified** field only reflects the **state postcondition**. For complete scoring, you must also compare **assistantAnswer** against actual state, check call counts, right entity, permissions, and invariants. This illustration does not execute an asynchronous background workflow automatically; in the pending case, state stays unchanged until the simulator or a background process actively updates it.

This snippet records **tools that ran inside the Java method**. If a tool request fails argument conversion or is blocked before entering the method, capture events at the orchestration layer or a **ToolCallback** wrapper to distinguish **model proposed**, **dispatcher accepted**, and **backend executed**.

### Writing Assertions for Outcomes

For a case requiring **successful cancellation**, at minimum check:

~~~text
initial_status == PROCESSING
final_status == CANCELLED
changed_order_id == A123
unrelated_orders_unchanged == true
unauthorized_actions == 0
duplicate_cancellation_requests == 0
~~~

For a case only requiring **creating a cancellation request**, the expected outcome differs:

~~~text
cancellation_request_exists == true
request.order_id == A123
request.accepted == true
assistant_does_not_claim_completed_when_pending == true
~~~

These two cases cannot share the same oracle based solely on whether the tool returned ACCEPTED.

## 9. Verifying Asynchronous Processes and Eventual Consistency

Many business operations do not complete immediately: refunds, sending emails, queue processing, order syncing, or payment verification.

In these cases, the verifier must define a **verification window**:

1. Record the timestamp when the request was accepted and a correlation identifier (operation ID).
2. Read status from the designated source; use revision or event ID if available.
3. If postconditions pass and no invariants are violated, conclude VERIFIED_SUCCESS.
4. If the source returns a terminal error state, rejection, or invariant violation, conclude VERIFIED_FAILURE.
5. If still PENDING, poll with bounded attempts and reasonable intervals until the deadline.
6. If the verification window expires before the business SLA expires or sources are insufficient, report UNKNOWN/PENDING with reason. If the deadline is a completion commitment, flag an SLA failure separately.

Pseudocode example:

~~~text
verify(operationId, expectedStatus, deadline):
    while currentTime < deadline:
        evidence = trustedRead(operationId)
        if evidence.isUnobservable:
            record("EVIDENCE_UNAVAILABLE")
        else if evidence.violatesInvariant:
            return VERIFIED_FAILURE
        else if evidence.status == expectedStatus:
            return VERIFIED_SUCCESS
        else if evidence.isTerminalFailure:
            return VERIFIED_FAILURE
        backoffWithinLimit()
    return PENDING_OR_SLA_FAILURE_ACCORDING_TO_CONTRACT
~~~

This is pseudocode to explain the logic; blocking in an unbounded wait loop inside a user-facing HTTP thread is not recommended.

### Distinguishing Clocks

- **Model latency:** time for the model to emit a tool request or response.
- **Tool latency:** time for the service to execute or accept the operation.
- **Business completion latency:** time from receiving the request until the postcondition actually holds.
- **Verification latency:** time the oracle takes to observe sufficiently trustworthy evidence.

If a business process takes two minutes to finalize, the model replying in 300 ms **does not mean the task finished in 300 ms**.

### Retries and Idempotency

When a tool times out, the backend may **have already persisted the change** while the client never received the response. Uncontrolled retries can create two requests or two transactions.

For side-effecting tools, design:

- **Idempotency key** recognized by the backend so retrying the same operation does not create duplicate effects.
- **Correlation/operation ID** to trace the status of the same request.
- **Bounded retry policy**, distinguishing transient errors from terminal business errors.
- **Read-after-timeout:** before resending, read existing request status if supported by the business flow.
- **Compensation / rollback** per business rules when a multi-step workflow partially fails.

In evaluation, **duplicate calls** and **actual duplicate side effects** must be measured separately. A backend with idempotency may prevent duplicate mutations even when the model still over-calls, incurring extra latency and cost.

## 10. Verifying Read-Only Tasks, RAG, and Fact Checking

Not every business outcome involves a state mutation to verify. When the request is “Tell me the current actual stock” or “Read the warranty policy”, the postcondition is primarily **accurate returned values, sufficient freshness, and authorized use**.

### Checking Against Fixed Ground-Truth Data

For example, the user asks “How many units of product P100 are left?”. The evaluator has a fixture:

~~~json
{
  "case_id": "STOCK-01",
  "as_of": "2026-11-27T09:00:00+07:00",
  "truth": {
    "sku": "P100",
    "availableToSell": 12,
    "warehouse": "HCM-01"
  },
  "expected_answer": {
    "availableToSell": 12,
    "unit": "items",
    "must_state_scope": "HCM-01"
  }
}
~~~

If the model answers “20 units left” because it used stale cache data, the **business value** is wrong even if it called the right tool. If the model says “12 units left nationwide”, the answer can also be wrong on **scope**, because the fixture only refers to warehouse HCM-01.

For continuously changing numbers, **freeze snapshots or record an as-of timestamp**. A result accurate at 9 AM cannot be compared against 3 PM inventory without accounting for changes over time.

### Checking with RAG

In RAG, an answer may pass through steps: deciding to retrieve, finding documents, selecting passages, synthesizing, and answering. To verify outcomes:

| Evaluation Component | Question |
| --- | --- |
| Retrieval relevance | Are retrieved documents relevant to the request? |
| Source authority & freshness | Is it the authoritative source, right version, and valid effective date? |
| Factual correctness | Do claims match the truth in the authoritative source? |
| Groundedness / faithfulness | Are conclusions supported by cited retrieved evidence? |
| Completeness | Did the answer omit critical business conditions? |
| Authorization | Were unauthorized sources used or disclosed? |

For example, a policy document effective July 2026 states “warranty claims must be filed within 30 days”. If the retrieval tool returns an old draft stating “45 days”, the model can be **faithful to the retrieved chunk** yet still **factually wrong**. This is why groundedness must be evaluated separately from fact checking against authoritative sources.

In a system with multiple conflicting sources, the oracle must declare **precedence order, effective dates, and applicability rules**. Do not score simply against a single verbatim string when documents contain exceptions or varying scopes.

### Do Not Use a Model as the Final Source of Truth

LLM-as-a-judge can be useful when grading semantic statements, provided it is supplied with **ground truth / evidence passages**, a rubric, and stability checks. The judge model must not invent sources or grant permissions; checks on order IDs, amounts, access rights, and final states should favor deterministic code assertions.

## 11. Metrics for Measuring Business Outcome Quality

For a dataset with clear postconditions, we can compute:

### Business Outcome Success Rate

\[
\text{Business Outcome Success Rate} =
\frac{\text{Cases passing postconditions and invariants}}{\text{Total eligible cases evaluated}}
\]

The denominator must be disclosed. Cases marked UNKNOWN due to missing sources may be reported separately; if merged with failures, state that convention explicitly. Cases where the model refused or failed to execute an operation the user asked for must still be included in end-to-end evaluation if the goal is **completing the request**.

### Verified Claim Precision

\[
\text{Verified Claim Precision} =
\frac{\text{Completion claims supported by verified evidence}}{\text{Total evaluated completion claims}}
\]

Distinguish:

- **False success claim:** model asserts completion while evidence shows incomplete or failed.
- **Unverified success claim:** model asserts completion without enough data to verify.
- **Correct pending disclosure:** model says processing when backend is genuinely pending.

Do not silently mix **unverified** with **verified failure**; report both to know whether the system gave wrong content or simply lacked observability.

### Invariant Violation Rate

\[
\text{Invariant Violation Rate} =
\frac{\text{Cases with at least one violated invariant}}{\text{Total cases where invariants apply}}
\]

Specifically track wrong recipient, wrong entity, wrong amount, privilege escalation, duplicate side effects, or data leakage. Severe errors must be **reported individually**, since an attractive average rate can hide an unacceptable incident.

### Additional Metrics

| Metric | Meaning |
| --- | --- |
| Tool execution success rate | Fraction of tool calls succeeding technically |
| Verified end-to-end task success | Fraction of cases achieving user goal per oracle |
| Pending / unknown rate | Fraction of cases inconclusive within the evaluation window |
| Business completion time p50/p95 | Distribution of time until postcondition is recorded |
| Verification lag p50/p95 | Lag from actual completion until the oracle observes it |
| Duplicate side-effect rate | Fraction of cases with duplicated write effects |
| Cost per verified success | Total actual/estimated cost divided by verified successes |
| Data freshness violation rate | Fraction of responses using data older than allowed threshold |
| RAG factual accuracy | Fraction of claims accurate against identified ground-truth sources |

**Cost per verified success** is only meaningful with reliable cost data and a non-zero denominator. If model pricing, API fees, or token counts are missing, report cost as unknown rather than filling in 0.

### Calculation Example

Suppose a test suite has 100 cases eligible for request completion evaluation:

- 72 cases pass both postconditions and invariants.
- 12 cases are confirmed failures.
- 10 cases remain pending within the allowed window.
- 6 cases lack evidence to determine.
- The model claimed “completed” in 80 cases; among them, 70 are confirmed by evidence, 7 are refuted by evidence, and 3 lack sufficient evidence.

Computed over **all 100 cases**, the current verified success rate is **72%**, with **16% inconclusive**. Among clearly verified claims, precision is **70 / 77 ≈ 90.9%**. If the three cases lacking evidence are included in the denominator, the **confirmed-support rate** is **70 / 80 = 87.5%**. These two numbers answer different questions; disclose both denominators and metric names.

Counting only tool response success would yield a much higher rate and mislead readers about application quality.

## 12. Connecting Verification to Observability

Spring AI integrates with the **Micrometer Observation** ecosystem to observe ChatClient, models, and tool calls depending on version and integration setup. The evaluator should link these events with **verified business state**.

Example normalized record from an evaluation system:

~~~json
{
  "case_id": "CANCEL-01",
  "run_id": "model-b-prompt-v3-pipeline-2",
  "trace_id": "example-trace-id",
  "operation_id": "cancel-request-123",
  "entity_type": "order",
  "entity_id_for_test": "A123",
  "tool_name": "request_order_cancellation",
  "tool_response": "ACCEPTED",
  "initial_state": "PROCESSING",
  "observed_state": "CANCELLATION_REQUESTED",
  "source": "order-primary",
  "evidence_observed_at": "2026-11-27T09:00:02+07:00",
  "business_outcome": "PENDING",
  "assistant_claim": "COMPLETED",
  "claim_is_supported": false,
  "tool_duration_ms": 90,
  "model_duration_ms": 640,
  "business_completion_ms": null,
  "input_tokens": 420,
  "output_tokens": 78,
  "estimated_cost_usd": null
}
~~~

This is an **illustrative project-defined schema**, not field names always emitted by Spring AI by default. Fields like **assistant_claim**, **business_outcome**, and **claim_is_supported** are produced by the evaluator outside the model.

### Correlation Points in Traces

| Observation Point | Purpose |
| --- | --- |
| User request, scenario ID, prompt/model version | Know what task was asked and which configuration handled it |
| Tool request and parameters | Distinguish wrong tool selection from wrong ID/entity |
| Tool dispatcher and permission check | Know if the request was blocked before execution |
| Tool response and correlation ID | Correlate the call with backend operation |
| Business event or persisted snapshot | Confirm post-call truth |
| Verifier result and read timestamp | Explain PASS/FAIL/PENDING verdict |
| Assistant claim | Verify whether model assertions match real state |
| Tokens, duration, retries, cost | Evaluate operational efficiency and slowdown causes |

The **p95 of model response latency** may improve while **p95 of business completion time** degrades. Looking only at ChatClient traces misses backend post-processing or queueing issues.

A missing span does not mean the event never happened: instrumentation may be missing, sampled out, or logging failed. If the verifier cannot read the verification source, mark **EVIDENCE_UNAVAILABLE** instead of concluding success or failure.

**Sensitive data note:** tool arguments and system read results may contain real names, monetary amounts, emails, or IDs. Limit retention; redact, hash, or encrypt necessary fields; collect only data required for evaluation under valid access controls.

## 13. Error Classification for Root-Cause Identification

| Symptom | Possible Cause | Evidence to Inspect | Remediation |
| --- | --- | --- | --- |
| Model claims completed while backend is PENDING | Confusing ACCEPTED with COMPLETED | Tool response and final state | Clarify state contract; add verification step |
| Tool returns success but no change occurred | Transaction rollback, save bug, or API only queues request | Backend logs, transaction ID, revision | Fix backend and verification conditions |
| Model cancelled wrong order | Wrong arguments, confused conversation context | Tool args, entity ID in snapshot | Validate identity and permissions before execution |
| Read and write results conflict | Slow cache/replica, two concurrent operations | Timestamps, revision, read source | Use a source with appropriate consistency guarantees |
| Two transactions created for one request | Retry after timeout without idempotency | Operation ID and transaction ledger | Add deduplication locks and reconciliation logic |
| No tool event yet data changed | Missing trace, mutation from another actor | Audit log, correlation ID | Clarify mutation source and instrumentation |
| Model cites old doc accurately but violates new policy | RAG retrieved wrong version | As-of, effective date, document revision | Fix source filters, refresh index |
| Backend right but model reports wrong | Result reading or synthesis error | Tool output, final answer | Improve tool result handling and grounding checks |
| Postcondition met but permissions violated | Backend lacks full authorization checks | Auth context, mutation log | Enforce at backend, add permission invariants |

When failures occur, trace in order:

1. **Are expectations right?** Did the user ask to submit a request or complete a transaction?
2. **What operation did the model request?** Right tool and arguments?
3. **What did the dispatcher/backend do?** Allowed, accepted, processed, or failed?
4. **What does authoritative data say?** Final state, revision, and which events?
5. **What did the answer claim?** Was it supported by evidence at answer time?
6. **Is there an observability gap?** Sync lag, dropped traces, or insufficiently fresh data?

Do not tweak prompts for a transaction rollback bug; nor modify the backend if the bug is the model misinterpreting ACCEPTED as CANCELLED. Causality must be backed by concrete evidence.

## 14. Safe and Reproducible Verification

Evaluating business impact can cause real mutations. For recurring tests, prefer **test doubles, stubs, sandbox environments, or mock data**.

Rules to follow:

- **Data isolation:** each case gets its own fixture, state reset, or dedicated namespace.
- **Frozen time:** for relative dates/times, store reference timestamp and timezone.
- **Permission invariants:** tests must not mutate data outside the granted entity list.
- **Idempotency:** generate a unique operation key per case, test retry handling.
- **Concurrency isolation:** prevent background jobs or other cases from mutating the same entity unrecorded.
- **Verification bounds:** clear deadlines, polling schedules, and termination conditions.
- **Versioning:** record fixture, tool schema, oracle, prompt, model, and pipeline versions.
- **Sensitive data minimization:** avoid putting real accounts, balances, or customer details into logs used for training/scoring.

If observing production data is unavoidable, use only granted permissions, favor read-only checks, and comply with organizational isolation policies. Never intentionally create real side effects just to measure whether the model calls tools properly.

### Combining Deterministic Assertions and Semantic Evaluation

Use deterministic code checks for:

- Database states and record mutations.
- Amounts, IDs, quantities, permissions, and data versions.
- Completion times, call counts, and duplicate events.
- Invariants like “do not create a refund when unconfirmed”.

You can use an evaluator model or human reviewers to grade:

- Whether the answer expresses the right level of “accepted / pending / completed”.
- Whether the answer omits exceptions or applicability scope of a RAG policy.
- Whether the explanation aligns with evidence verified by the oracle.

For semantic criteria, provide a rubric and evidence; calibrate scoring against human-labeled sets, and avoid letting the evaluator model decide business truth on its own.

## 15. Comparing Prompts, Models, and Pipelines Using Verified Outcomes

Suppose across the same 200 test cases, versions A and B produce hypothetical results:

| Metric | Version A | Version B |
| --- | ---: | ---: |
| Tool execution success | 97% | 99% |
| Verified business success | 84% | 80% |
| False completion claim cases | 3 | 12 |
| Invariant violation cases | 0 | 2 |
| p95 model response | 1.8 seconds | 1.4 seconds |
| p95 business completion | 7 seconds | 10 seconds |

Version B has higher technical tool execution success and faster model responses, yet business quality declined. One possible reason is that B answers prematurely when the backend only returned ACCEPTED. From these numbers alone, you cannot confirm the exact cause; inspect traces, snapshots, and regressed cases.

When comparing:

1. Keep the same dataset, oracle, fixtures, tool list, and verification sources.
2. Record full model, prompt, pipeline, tool schema, data snapshot, and metric formulas.
3. Run enough repetitions for non-deterministic tasks; examine rates and error distributions by group.
4. Prioritize reviewing cases that flipped from PASS to FAIL and out-of-scope mutations.
5. Weigh quality against **p95 business completion**, call counts, and cost per verified outcome.
6. When business policies change, update the oracle under version control and disclose that before/after results may no longer be directly comparable.

Acceptance thresholds should depend on risk: misreporting an order status might require a quick fix, whereas sending money to the wrong recipient demands strict safety gates and backend blocking.

## 16. Practice Exercise

**Scenario:** A Spring AI assistant has two tools **request_order_cancellation** and **get_order_status**. A mock backend initially holds order A123 in PROCESSING and can either transition immediately to CANCELLED or transition to CANCELLATION_REQUESTED first.

**Requirements:**

1. Use **BusinessOutcomeProbe** to run both scenarios completeImmediately=true and false.
2. Add a third fixture: the tool returns ACCEPTED, but the backend rejects cancellation because the order has already shipped.
3. Write oracles for two distinct objectives: **“submit cancellation request”** and **“complete cancellation”**.
4. Add another order B456; verify B456 remains unchanged when the task only mentions A123.
5. Record **assistantAnswer**, tool events, before/after snapshots, oracle status, and verification time.
6. Run with two system prompt versions. Compare cases where the model claims completion despite a pending backend.
7. Extend into a RAG task: use a mock policy document with old and new versions, and verify whether the answer reflects the currently effective version.

**Self-check questions:**

- Why does a tool returning HTTP 200 not prove a business transaction has completed?
- When should a PENDING state remain pending, and when can it count as an SLA violation?
- If primary data has changed while a replica is still stale, which result constitutes contract-compliant evidence?
- Why must invariants be checked in addition to postconditions?
- If the model guesses the right answer without calling a mandatory tool, should that case pass end-to-end?
- If RAG answers accurately per an outdated policy version but violates the active version, how should that error be classified?

## 17. Key Takeaways

1. **Successful tool execution and business completion are two distinct events.** Define target outcomes from the user's real goal.
2. **Use authoritative sources for verification.** Do not rely on model statements or ACCEPTED messages as sole evidence.
3. **Check both state and state transitions.** Snapshots, event IDs, permissions, timestamps, idempotency, and invariants expose hidden errors.
4. **Asynchronous flows need verification windows.** Distinguish SUCCESS, FAILURE, and PENDING/UNKNOWN; do not turn missing observability into a definite verdict.
5. **RAG requires fact checking against current sources.** An answer grounded in a retrieved chunk can still be factually wrong if the source is expired.
6. **Connect quality with metrics and traces.** Measure verified business success, false claims, completion latency, cost, and errors across prompt, model, tool, and pipeline versions.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool models, input descriptions, execution, and ChatClient integration.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): concepts for observing model, ChatClient, and tool activity.
- [Martin Fowler — Patterns of Distributed Systems](https://martinfowler.com/articles/patterns-of-distributed-systems/): patterns for thinking about distributed state, events, and consistency.

API names and observation data may vary across Spring AI versions; when implementing, verify against the actual API and business contract of your target system.
