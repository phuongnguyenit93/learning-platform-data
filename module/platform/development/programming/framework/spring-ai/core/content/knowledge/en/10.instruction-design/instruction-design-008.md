# Breaking Complex Tasks into Verifiable Steps

## Lesson Objectives

After this lesson, you can:

- Recognize when an AI request needs to be broken into multiple steps.
- Decompose a large goal into smaller tasks with clear inputs, outputs, and completion conditions.
- Determine dependency order, which steps can run independently, and which steps require checks before continuing.
- Orchestrate steps using a Spring Boot service combining `ChatClient`, `ChatModel`, and structured output.
- Handle errors, retries, state persistence, and result evaluation without delegating business authority to the model.

## Why Break Down Complex Tasks?

A request such as "read the ticket, check policy, determine priority, and reply to the customer" involves several distinct jobs. The model needs to understand ticket content, classify the issue, and draft a response. The application needs to retrieve the active policy, verify access permissions, and validate information before sending a reply.

If everything is requested in a single prompt, the model must handle multiple goals simultaneously. When an output is wrong, it is hard to tell whether the error came from understanding the data, classification, policy lookup, or response generation. The output also easily turns into a prose block that is difficult to verify in code.

Breaking a task into verifiable steps gives each step a narrow objective, an output contract, and a checkpoint. The application can detect errors early, rerun only the necessary step, track progress, and decide whether to proceed or require human review.

Spring AI provides APIs to call models and convert results into Java types. Orchestrating a multi-step workflow is usually handled by the application's service or workflow layer. `ChatClient` does not automatically turn a long prompt into a reliable business workflow.

## When Should You Decompose?

Consider breaking down a request when it exhibits one or more of these signs:

- Multiple distinct outputs are needed, such as extracting facts, classifying, and generating content.
- A step needs data from another system like a database, document repository, or internal API.
- A step must validate conditions before proceeding.
- Certain steps require different models or parameters.
- Outputs need to be reviewed, approved, or audited.
- If a step fails, you need to retry or resume without rerunning the entire workflow.

Do not split a simple task into multiple model calls unnecessarily. Each call adds latency, cost, and another potential point of failure. Prefer Java code when rules can be expressed deterministically and calculations require exact precision.

## Process for Decomposing a Request

You can follow these steps to design a workflow:

1. **Define the final output:** what must the user or downstream system receive?
2. **List inputs and sources:** what data is already available, and what data must be retrieved?
3. **Separate distinct actions:** extraction, classification, lookup, calculation, drafting, verification.
4. **Identify dependencies:** which step depends on a prior step's output? Which steps can run in parallel?
5. **Define per-step contracts:** input types, output types, constraints, and completion criteria.
6. **Place verification checkpoints:** check structure, value domains, facts, and permissions before using results.
7. **Specify error and branch handling:** retry, request additional information, escalate for review, or halt the workflow.

Each step should answer three questions: what it receives, what it produces, and what condition allows the next step to run.

## Example: Handling a Customer Support Ticket

Overall requirement: read a ticket, identify the handling group, look up policy, and draft a reply for support staff.

This can be decomposed into:

| Step | Task | Output | How to Verify |
|---|---|---|---|
| 1. Extract | Capture the issue, product, and facts stated by the customer. | `TicketFacts` | Required fields, lengths, and data provenance. |
| 2. Classify | Choose category, urgency, and review flag. | `TicketClassification` | Category/urgency belong to allowed enums. |
| 3. Lookup | Find the policy matching the category and current version. | `PolicyContext` | Query via an authorized service; verify policy ID and active status. |
| 4. Draft | Create a draft based on retrieved facts and policy. | `ReplyDraft` | No commitments or information added outside sources. |
| 5. Verify | Inspect the draft and decide its status. | `ReviewDecision` | Business rules and approval requirements. |

Dependency flow:

```mermaid
flowchart TD
    A[Receive ticket] --> B[Extract facts]
    B --> C{Facts valid?}
    C -- No --> H[Request info or review]
    C -- Yes --> D[Classify ticket]
    D --> E{Category and urgency valid?}
    E -- No --> H
    E -- Yes --> F[App looks up policy]
    F --> G[Model writes reply draft]
    G --> I[Validate content and rules]
    I --> J{Meets criteria?}
    J -- No --> H
    J -- Yes --> K[Await staff approval]
```

Policy lookup is performed by the application using an authoritative data source. The model can help identify the category used to select the query, but should never fabricate policy text or treat pretrained knowledge as current policy.

## Input and Output Contracts for Each Step

The output of an earlier step often becomes the input of the next step. Therefore, avoid passing free-form prose when the next step needs specific fields.

Example data type definitions:

```java
public record TicketFacts(
    String issue,
    String product,
    boolean mentionsPayment,
    List<String> missingInformation
) {}

public enum TicketCategory {
    BILLING, LOGIN, DELIVERY, OTHER
}

public enum Urgency {
    LOW, MEDIUM, HIGH
}

public record TicketClassification(
    TicketCategory category,
    Urgency urgency,
    boolean needsHumanReview,
    String rationale
) {}

public record ReplyDraft(
    String subject,
    String body,
    List<String> policyReferences
) {}
```

Java types make contracts between steps explicit. Using enums constrains value domains at the application layer. If the model returns an unconvertible value or omits a required field, the verification step must reject the result rather than silently picking a default.

## Implementing Each Step with `ChatClient`

A model step should have its own focused prompt, receive only necessary data, and return a clear output type.

Example extraction step:

```java
TicketFacts facts = chatClient.prompt()
    .system("""
        Extract facts stated directly in the ticket.
        Do not speculate on information that does not appear.
        If facts are missing, record them in missingInformation.
        """)
    .user(ticketText)
    .call()
    .entity(TicketFacts.class);
```

Example classification step receiving extracted facts:

```java
TicketClassification classification = chatClient.prompt()
    .system("""
        Classify the ticket by category and urgency.
        Use only the defined enum values.
        If information is ambiguous or risky, set needsHumanReview=true.
        """)
    .user(user -> user
        .text("Classify the following ticket facts: {facts}")
        .param("facts", facts.toString()))
    .call()
    .entity(TicketClassification.class);
```

`entity(...)` asks Spring AI to convert the output into a Java type. This is a conversion step, not proof that the data is correct. The application must still validate nulls, enums, lengths, and business relationships before continuing.

For complex data, do not rely on a record's `toString()` as a long-term serialization contract. Produce JSON or a clear field-named representation so prompts stay readable and stable. For example, you can use Jackson's `ObjectMapper` to serialize `facts` into JSON before passing it to the template.

## Orchestrating Steps in a Service

An orchestrator service coordinates execution order, invokes the appropriate components, and decides when to stop. The example below illustrates the overall structure:

```java
@Service
public class TicketWorkflowService {

    private final TicketExtractionService extractionService;
    private final TicketClassificationService classificationService;
    private final PolicyService policyService;
    private final ReplyDraftService replyDraftService;
    private final TicketValidator validator;

    public TicketWorkflowService(
        TicketExtractionService extractionService,
        TicketClassificationService classificationService,
        PolicyService policyService,
        ReplyDraftService replyDraftService,
        TicketValidator validator
    ) {
        this.extractionService = extractionService;
        this.classificationService = classificationService;
        this.policyService = policyService;
        this.replyDraftService = replyDraftService;
        this.validator = validator;
    }

    public WorkflowResult process(String ticketText) {
        TicketFacts facts = extractionService.extract(ticketText);
        validator.validateFacts(facts);

        TicketClassification classification =
            classificationService.classify(facts);
        validator.validateClassification(classification);

        if (classification.needsHumanReview()) {
            return WorkflowResult.needsReview(facts, classification);
        }

        PolicyContext policy = policyService.findCurrentPolicy(
            classification.category()
        );

        ReplyDraft draft = replyDraftService.create(facts, policy);
        validator.validateDraft(draft, facts, policy);

        return WorkflowResult.readyForApproval(
            facts, classification, policy, draft
        );
    }
}
```

The services and `WorkflowResult` type in this example are application-defined components. The main takeaway is that the orchestrator checks outputs after every step and halts when conditions are not met. If the ticket needs review, do not proceed to draft a response as though the classification were certain.

## Identifying Which Steps Can Run in Parallel

Two steps can run in parallel if they are data-independent and do not require each other's outputs. For example, after receiving a ticket, the application can extract product details and detect language independently if both only need the raw text. Conversely, looking up policy by category must wait for classification.

Dependencies can be modeled as a graph:

```mermaid
flowchart LR
    A[Raw ticket] --> B[Extract facts]
    A --> C[Detect language]
    B --> D[Classify]
    D --> E[Lookup policy]
    B --> F[Validate facts]
    C --> G[Select reply language]
    E --> H[Draft reply]
    F --> H
    G --> H
```

If independent steps need to call a model, they can run via `CompletableFuture`, Reactor, or the application's orchestration mechanism. Only run in parallel with explicit concurrency limits, timeouts, and error handling. Parallelization does not reduce model cost; it can increase concurrent requests and hit rate limits sooner.

Never run write or state-mutating operations in parallel if their ordering affects business outcomes.

## Mid-Workflow Verification

A verification checkpoint is a condition that must hold before passing an output to the next step. Checks can be grouped into layers:

| Verification Layer | Example | Appropriate Place |
|---|---|---|
| Structural | Valid JSON parse, required fields present, correct data types. | Converter, Bean Validation, or validator. |
| Value domain | Category is in enum, urgency is within allowed set. | Java domain/service. |
| Consistency | End date is not before start date; line-item sum matches invoice total. | Java logic or source system. |
| Data provenance | Policy ID exists and is currently effective. | Authoritative repository or service. |
| Permissions | User is permitted to view the ticket or send a reply. | Security/backend. |
| Content quality | Draft does not add commitments outside policy. | Rule-based checks and/or human reviewer. |

Models can propose facts or classifications. Calculations, enum checks, policy verification, authorization, and execution decisions should be handled by code or authoritative data sources.

## Error Handling, Retries, and Workflow Resumption

In a multi-step workflow, errors can happen at any stage:

- Model timeout or provider rate limit.
- Unparseable output or missing fields.
- Conflicting or insufficient facts to proceed.
- Source system cannot find a policy.
- Draft fails validation.
- User lacks permission to execute the next action.

Do not retry all errors identically. Transient network errors can be retried with backoff and a bounded retry count. Invalid output errors can trigger a single bounded format-repair attempt or escalate to review. Permission errors must stop immediately. Missing data requires requesting additional input rather than calling the model repeatedly with the exact same input.

For long-running workflows, persist per-step state:

| Status | Meaning |
|---|---|
| `PENDING` | Not yet started. |
| `RUNNING` | Currently executing. |
| `SUCCEEDED` | Completed and passed verification. |
| `FAILED` | Technical failure or invalid output. |
| `NEEDS_INPUT` | Additional data required. |
| `NEEDS_REVIEW` | Requires review by an authorized human. |
| `SKIPPED` | Not needed due to a conditional branch. |

Store redacted inputs and outputs, prompt version, model, timestamps, errors, and status keyed by request ID. When resuming, rerun only retryable steps and their dependents. Use idempotency keys for write operations to prevent duplicate records or actions.

## Distinguishing Orchestration from Asking the Model to Plan

You can ask a model to suggest steps, but the application should not hand complete orchestration control over to a free-form plan generated by the model. A generated plan can omit steps, invoke inappropriate tools, or enter infinite loops.

For critical workflows, define valid steps in code or workflow configuration. The model can assist with classification, extraction, or proposing the next step from a bounded set of options. The application's orchestrator validates that selection and enforces state-transition rules.

You do not need to ask the model to expose all internal reasoning. If explainability is required, request concise, verifiable outputs such as facts used, cited sources, rationale for choosing a label, and review indicators. This provides information for output evaluation, not a hidden reasoning transcript of the model.

## Testing a Multi-Step Workflow

Testing should cover both individual steps and the end-to-end flow:

1. **Per-step unit tests:** valid inputs, missing fields, long data, and conflicting content.
2. **Contract tests:** one step's output can be consumed by the next step; enums and schemas are checked.
3. **Branch tests:** needs-review, missing policy, insufficient facts, and permission errors all halt at the right point.
4. **Retry tests:** transient errors retry with bounds; non-retryable errors do not loop.
5. **Resume tests:** workflow can resume from a checkpoint without repeating completed operations.
6. **Concurrency tests:** independent steps run in parallel within limits; dependent steps wait for the right outputs.
7. **Integration/evaluation tests:** run against a real provider on a representative dataset to assess per-step quality and final outcomes.

Because model outputs are non-deterministic, do not compare responses verbatim alone. Check structure, value domains, required facts, branching decisions, and quality criteria. Record model, prompt version, and configuration to enable comparisons across changes.

## Workflow Observability and Cost

Each model step adds latency and cost. Record metrics per step instead of measuring total duration alone:

- Step name and prompt version.
- Provider/model used.
- Processing duration and retry count.
- Token usage or usage metadata if returned by the provider.
- Validation status and error category.
- Access-controlled request ID, conversation ID, or workflow ID.

Avoid logging entire tickets, prompts, or customer data unnecessarily. Log reference IDs and redacted metadata for investigation. Track the rate of steps needing review, invalid-output rate, and cost per workflow to see which steps need improvement or can be replaced with deterministic logic.

## Workflow Design Checklist

- [ ] Final output and consuming user/system are clearly defined.
- [ ] Each step has a narrow objective and clear inputs/outputs.
- [ ] Dependencies and execution order are explicitly modeled.
- [ ] Deterministic steps are handled by code or authoritative data sources.
- [ ] Model outputs are converted to typed structures and verified before continuing.
- [ ] Stop, clarification, and review branches exist when conditions fail.
- [ ] Retries are bounded and distinguish transient errors from non-retryable ones.
- [ ] State and checkpoints are persisted if the workflow must resume after failure.
- [ ] Access permissions and data-mutating actions are controlled in the backend.
- [ ] Unit tests, integration/evaluation tests, and per-step metrics are in place.

## Key Takeaways

- Decompose complex tasks when there are multiple goals, dependencies, data sources, or review checkpoints.
- Each step needs a verifiable input/output contract and completion condition.
- `ChatClient` and structured output implement individual steps; the application's service/workflow coordinates sequence and state.
- Use code for deterministic rules, calculations, authoritative queries, and authorization.
- Run only independent steps in parallel; bound concurrency and handle per-step errors.
- Persist checkpoints, apply controlled retries, test branches, and monitor cost/latency across the entire workflow.
