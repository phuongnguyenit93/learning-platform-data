# Validating Results Before Persisting Data or Executing Actions

In a Spring AI application, a model can classify requests, extract data fields, propose changes, or generate an action plan. However, a model's response is only AI-generated data. Before saving it to a database or using it to send notifications, issue refunds, update records, or call external services, the application must verify the result against deterministic rules.

Converting a response into a DTO does not prove the data is correct. Structured output gives data a well-defined shape; validation checks structure and value ranges; business services verify source facts and permissions; and transactions plus duplicate-execution protections guard writes. These layers must work together before any AI output is allowed to cause a real effect.

## 1. The Model Proposes, the Application Decides

A safe integration flow separates proposal generation from business decisions:

```mermaid
flowchart TD
    A[User request] --> B[Verify identity and permissions]
    B --> C[ChatClient / ChatModel]
    C --> D[Structured output or response]
    D --> E[Check schema and data types]
    E --> F[Check value domain]
    F --> G[Cross-check source data and permissions]
    G --> H[Evaluate business policy]
    H --> I{Allowed to proceed?}
    I -->|No| J[Reject or request clarification]
    I -->|Needs confirmation| K[Display preview]
    K --> L[Authorized user confirms]
    L --> M[Transaction + idempotency]
    I -->|Auto-allowed| M
    M --> N[Commit and record audit/outbox]
    N --> O[Execute controlled side effect]
```

The model is not the authority that grants permissions, approves transactions, or decides which data may be written. It can produce a helpful proposal, but the application must verify that proposal against identity, source-of-truth data, and active policies.

For example, a model might extract from a customer request that a refund of 500,000 VND is requested for order `ORD-1042`. The backend must still verify that the order belongs to the current customer, is eligible for a refund, has enough remaining refundable balance, and that the user is authorized to request that operation.

## 2. Distinguishing Verification Layers

Do not collapse every check into a single JSON parsing step. Each layer catches a different kind of flaw:

| Verification Layer | Question | Example |
| --- | --- | --- |
| Parse/deserialize | Can the response be converted into a Java type? | Valid JSON, compatible field types |
| Schema validation | Are required fields present with the right structure? | `orderId` is non-blank, `amount` is numeric |
| Domain validation | Do values fall within valid bounds? | Positive amount, status code in allowlist |
| Source-of-truth verification | Do facts match the authoritative system? | Order exists, current balance and status match |
| Authorization | Does the caller have access to the resource/action? | Order belongs to tenant and user may request refunds |
| Business policy | Does the operation satisfy business rules? | Order not yet refunded, amount within refundable cap |
| Approval | Does a user or authorized approver need to confirm? | Refund above threshold requires manager approval |
| Execution safety | Is the write atomic and protected against duplicates? | Transaction, optimistic lock, idempotency key |

An output can pass schema validation and still violate business rules. For instance, `amount = 500000` is a valid positive number, yet if the order only has 200,000 VND remaining refundable, the operation must still be rejected.

## 3. Converting ChatClient Results into a DTO

For an extraction task, define a record as the output type:

```java
import java.math.BigDecimal;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

record RefundProposal(
        @NotBlank
        String orderId,

        @NotNull
        @DecimalMin("0.01")
        BigDecimal amount,

        @NotBlank
        @Size(max = 300)
        String reason) {}
```

Then ask `ChatClient` to convert the response into the Java type:

```java
RefundProposal proposal = chatClient.prompt()
        .system("""
                Extract a refund proposal from the request.
                Populate only orderId, amount, and reason.
                Do not decide whether the user has refund permissions.
                Do not guess values that do not appear in the request.
                """)
        .user(customerRequest)
        .call()
        .entity(RefundProposal.class);
```

`entity(RefundProposal.class)` converts the content into a DTO. Depending on the provider and configuration, Spring AI may use an output converter or supported structured-output mechanism. Do not assume every model enforces JSON Schema identically. Even when conversion succeeds, still run validation and business checks.

## 4. Running Bean Validation After Conversion

Annotations such as `@NotBlank`, `@DecimalMin`, and `@Size` only declare rules. The application must invoke a validator or pass through a boundary where Bean Validation is active.

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import java.util.Set;

void validateProposal(RefundProposal proposal, Validator validator) {
    if (proposal == null) {
        throw new InvalidModelOutputException("Model did not return a proposal.");
    }

    Set<ConstraintViolation<RefundProposal>> violations =
            validator.validate(proposal);

    if (!violations.isEmpty()) {
        throw new InvalidModelOutputException("Proposal failed schema validation.");
    }
}
```

In production code, `InvalidModelOutputException` is an application-defined business exception. You can log field names and validation codes for diagnostics, while keeping sensitive payloads out of logs. You do not need to expose detailed validator internals to end users.

If you rely on `@Valid` in a controller or service, verify validation is actually triggered at that point. For a DTO newly produced by a model inside a service, calling `Validator.validate(...)` explicitly is clear and direct.

## 5. Checking Value Domains and Normalization

Schema validation alone is usually insufficient. The application should check value-domain and representation rules:

- Monetary amounts must use `BigDecimal`, never `double` for financial math.
- Status codes, task types, and categories must belong to an allowed set.
- Dates and times must carry explicit time zones or conventions; never guess ambiguous dates.
- IDs must have valid formats, though valid format does not prove a record exists.
- Strings need length limits, business normalization, and control-character handling.
- Lists need element-count bounds and deduplication when required by the contract.
- URLs, emails, or identifiers must be parsed and checked against target policies.

Do not "repair into validity" a critical value by rounding, converting units, or guessing missing parts. If a model outputs an amount without a clear currency unit, ask for clarification or reject rather than assuming VND.

## 6. Cross-Checking Authoritative Source Data

Critical facts must be verified against the application's authoritative data sources. The model should never act as the source of truth for account status, ownership, balances, or transaction history.

For example, upon receiving a `RefundProposal`, the backend must:

1. Obtain the principal and tenant from the authenticated security context.
2. Query the order scoped by both `orderId` and tenant/user.
3. Read current status and remaining refundable amount from the database or domain service.
4. Check that the proposal does not exceed the refundable amount.
5. Verify the order has not been cancelled, closed, or already fully refunded per policy.
6. Verify the caller has permission to request or approve the operation.

Never use a model-generated `userId`, `tenantId`, or role to make authorization decisions. Those values must come from a trusted authentication/authorization context.

## 7. Service Example Creating a Preview Instead of Refunding Immediately

A safe design lets the model generate a proposal, after which the backend builds a preview from verified data:

```java
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

record RefundPreview(
        String orderId,
        BigDecimal requestedAmount,
        BigDecimal refundableAmount,
        String reason,
        boolean confirmationRequired) {}

@Service
class RefundProposalService {

    private final ChatClient chatClient;
    private final Validator validator;
    private final OrderRepository orderRepository;
    private final RefundPolicy refundPolicy;

    RefundProposalService(
            ChatClient chatClient,
            Validator validator,
            OrderRepository orderRepository,
            RefundPolicy refundPolicy) {
        this.chatClient = chatClient;
        this.validator = validator;
        this.orderRepository = orderRepository;
        this.refundPolicy = refundPolicy;
    }

    RefundPreview propose(String requestText, AuthenticatedUser user) {
        RefundProposal proposal = chatClient.prompt()
                .system("Extract a refund proposal; do not decide refund permissions or eligibility.")
                .user(requestText)
                .call()
                .entity(RefundProposal.class);

        validateProposal(proposal, validator);

        Order order = orderRepository
                .findByIdAndTenantId(proposal.orderId(), user.tenantId())
                .orElseThrow(() -> new ResourceNotFoundException("Order not found."));

        BigDecimal refundable = refundPolicy.refundableAmount(order, user);
        if (proposal.amount().compareTo(refundable) > 0) {
            throw new BusinessRuleViolationException("Proposed amount exceeds refundable limit.");
        }

        return new RefundPreview(
                order.getId(),
                proposal.amount(),
                refundable,
                proposal.reason(),
                refundPolicy.requiresConfirmation(order, proposal.amount(), user)
        );
    }
}
```

`AuthenticatedUser`, `OrderRepository`, `RefundPolicy`, `Order`, and the exceptions are hypothetical application domain types. The central point is that permissions and amounts are verified by the backend. `RefundPreview` is only a preview; this method does not execute the refund yet.

## 8. User Confirmation Before High-Impact Actions

For operations affecting money, personal data, access rights, or external communications, separate proposal from confirmation:

1. The model creates a proposal.
2. The backend validates schema, source data, permissions, and policy.
3. The backend creates an immutable or versioned preview.
4. The UI clearly displays the target entity, amount, details, and impact.
5. An authorized user explicitly confirms that exact proposal.
6. The backend re-checks conditions at execution time before committing.

Do not treat an old "sounds good" in a chat transcript as confirmation for future actions. Confirmation must bind to a specific proposal, specific user, expiration window, and specific data version. If source data changes after the preview was shown, require re-confirmation or reject execution.

For low-risk actions, the application may allow automatic execution after passing deterministic checks. The degree of automation must rest on approved policies and blast radius, never on model-reported confidence.

## 9. Transactions, Locking, and Re-Checking Before Writing

Between generating a preview and receiving user confirmation, the order state may change. Therefore, never rely solely on stale check results when executing the action.

Inside the execution transaction, the backend must:

- Reload the record within the proper tenant and permission scope.
- Lock the record or use optimistic locking/versioning to detect concurrent updates.
- Recompute allowed amounts/conditions from the latest data.
- Verify the proposal has not expired, been revoked, or already been executed.
- Persist the mutation and audit record in the same database transaction whenever possible.
- Emit external events only after the transaction commits successfully.

For example, if two concurrent requests partially refund the same order, both must not read the same stale `refundableAmount` and exceed the total allowed refund. Use proper locking, optimistic versions, or conditional updates in the database.

## 10. Idempotency to Prevent Duplicate Execution

Network retries, client resubmissions, or repeated button clicks can submit the same action multiple times. For operations creating transactions or calling external services, use an idempotency key or unique business key.

An idempotency key should:

- Be generated or validated on the backend per proposal and user.
- Be scoped clearly by tenant and action type.
- Be persisted with a unique constraint in the database or a store with appropriate consistency.
- Return the existing result when the same key is sent again.
- Never depend on a random string generated by the model.

Do not retry non-idempotent operations merely because the client missed a response. A timeout may have occurred after the target system completed the action. Before retrying, check status using the idempotency key or transaction reference.

## 11. External Transactions and the Transactional Outbox

A database transaction cannot automatically roll back an external API such as a payment gateway or email service. A common approach writes the business mutation and an outbox event in the same transaction:

```mermaid
flowchart TD
    A[Validated proposal and confirmation] --> B[Database transaction]
    B --> C[Update business state]
    B --> D[Write outbox event]
    C --> E[Commit]
    D --> E
    E --> F[Outbox worker reads event]
    F --> G[Call payment/email/external API]
    G --> H[Update delivery status and controlled retries]
```

The outbox worker must pass an event ID or idempotency key when calling the downstream system. If the worker restarts after an error, the downstream system must not execute the side effect twice. This is an asynchronous reliability mechanism, not an automatic feature provided by Spring AI.

## 12. Never Let the Model Control Action Targets or Permissions

When the model proposes an action, the backend must map that proposal to a narrow, pre-defined API. Never let the model generate SQL, shell commands, arbitrary URLs, or target service names and execute them directly.

For example, instead of letting the model return a URL to call, define an action enum:

```java
enum SupportAction {
    LOOKUP_ORDER,
    CREATE_SUPPORT_TICKET,
    REQUEST_REFUND
}

record ActionProposal(
        SupportAction action,
        String referenceId,
        String explanation) {}
```

The backend switches on the enum to invoke registered services. Each branch enforces its own permissions, argument checks, tenant scope, and policies. If an action is outside the allowlist or fields are invalid, halt execution.

Tool calling follows the same principle. The model proposes a tool call; the callback/backend verifies arguments and the principal before executing. Content moderation or valid structured output never replaces authorization.

## 13. Handling Missing, Invalid, or Conflicting Outputs

Not every response can be turned into an action. The application must define how to handle anomalies:

| Scenario | Appropriate Action |
| --- | --- |
| Unparseable JSON | Flag output as invalid; optionally perform bounded regeneration if task permits |
| Missing required fields | Ask for missing info or reject the proposal |
| Out-of-domain values | Block before querying or writing data |
| Nonexistent ID | Do not substitute a similar-looking ID; ask for clarification or return an error |
| Facts conflict with database | Trust the authoritative source and record the discrepancy |
| User lacks permission | Reject without disclosing whether data exists if policy forbids it |
| Empty model output or truncated response | Never persist as a complete result |
| Policy requires approval | Transition to pending confirmation/approval state |

Do not catch exceptions and substitute seemingly valid defaults. For example, never replace a missing `amount` with `0` and proceed as if the model proposed zero refund. Preserve an explicit error state so callers can decide.

## 14. Recording Provenance and Audit Trails

When a record is created or updated based on AI output, store enough context to explain the decision later:

- Request ID/correlation ID of the business flow.
- Provider, model, and prompt/template version.
- Proposal ID and schema version.
- Parse, validation, and business policy check outcomes.
- Authoritative data sources checked and versions of involved records.
- Confirming user or service and confirmation timestamp.
- Idempotency key, transaction ID, and execution status.
- Final decision: allow, reject, review, or executed.

Do not log full prompts, responses, or personal data into audit logs by default. Store reference IDs and reason codes, keeping sensitive payloads in protected storage with separate access controls and retention limits. Never log API keys, access tokens, or secrets.

## 15. Testing the Boundary Between AI and Business Logic

Tests must prove that invalid outputs cannot cause real side effects. Include coverage for:

1. **Schema:** valid DTO responses, missing fields, wrong types, malformed JSON, and empty responses.
2. **Domain:** negative numbers, out-of-range numbers, invalid dates, non-allowlisted enums, and oversized strings.
3. **Source of truth:** nonexistent IDs, mutated data, and orders in invalid states.
4. **Authorization:** cross-tenant users, unauthorized users, and permissions revoked after preview creation.
5. **Confirmation:** unconfirmed proposals, confirming stale proposals, expired proposals, and data changed after preview.
6. **Concurrency:** two concurrent requests modifying one record and version conflicts.
7. **Idempotency:** the same key sent multiple times produces only one side effect.
8. **External effects:** outbox redelivery does not duplicate transactions or notifications.
9. **Provider failures:** timeouts, rate limits, parse failures, and incomplete model responses.
10. **Audit:** decisions and provenance are recorded without leaking secrets or unnecessary data.

Unit tests should mock `ChatClient` or the model boundary to supply deterministic input DTOs. Test business policies with fixed fixtures rather than depending on a live model. Integration tests with real providers only need to verify conversion and rubric-based quality; never rely on a single non-deterministic response as proof that your write pipeline is safe.

## 16. Self-Check

1. Why does converting a response into a DTO not guarantee the data is valid for business use?
2. Distinguish schema validation, source-of-truth verification, and authorization.
3. Which facts must be re-queried from authoritative systems before executing a refund?
4. Why should high-impact actions create a preview and require explicit confirmation?
5. How do transactions and optimistic locking handle concurrent state changes?
6. How do idempotency keys protect the system against retries and duplicate requests?
7. What problem does the Transactional Outbox solve when calling external services?
8. Why should a model never generate URLs, SQL, or commands for direct execution?
9. What audit information should be saved without logging full sensitive payloads?

Model-generated results should enter business workflows only after passing parsing, validation, source cross-checking, authorization, and policy checks. For impactful actions, require appropriate confirmation, re-verify data inside the transaction, and prevent duplicate execution. This architecture lets Spring AI assist decisions while keeping full control over data integrity and side effects on the backend.
