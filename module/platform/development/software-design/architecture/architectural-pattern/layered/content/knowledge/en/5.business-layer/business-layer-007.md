# Separating Business Rule Checks from Input Syntax Validation

In a layered architecture, data entering the system typically passes through two groups of checks with distinct purposes. **Input syntax and structural validation** determines whether the data conforms to the format published by the interface. **Business rule validation** determines whether the request is valid under the states, policies, and invariants of the business operation.

Distinguishing these two groups helps place code in the right layer. The presentation layer handles request parsing, data types, required fields, and protocol formatting. The application layer orchestrates the use case and checks requiring use-case context. The business model protects invariants and rules that must hold whether the action is invoked from a REST API, CLI, message consumer, or background job. As a result, a syntactically valid JSON request must still obey business rules, and critical rules are not bypassed when the system adds new communication channels.

## 1. Two different validation questions

Consider a money transfer API between two accounts. The caller sends JSON with a source account ID, a target account ID, and an amount. Two questions need answers:

- **Does the data match the transport contract?** Is the JSON parseable? Are the account IDs valid UUID formats? Is the amount field numeric and within the representation limits accepted by the API?
- **Is the transaction permitted by business rules?** Is the source account active? Does the account have sufficient balance? Are these two accounts allowed to transfer to each other? Does the transaction exceed limits?

A completely valid JSON payload can still request transferring money from a locked account or an account with insufficient balance. Conversely, a business-valid request cannot be processed if the submitted payload has syntax errors or missing required fields.

| Criterion | Input Syntax/Structure Validation | Business Rule Validation |
|---|---|---|
| Question | Does the data match the channel's format and contract? | Is the action valid in the current business context? |
| Examples | Valid JSON, parseable UUID, required fields present, amount in proper decimal format. | Active account, sufficient balance, user authorized to transfer, transaction within limits. |
| Typical Location | Presentation adapter: controller, parser, request DTO validator. | Application layer, domain model, or domain policy depending on rule ownership. |
| Depends on | Protocol, request structure, and input contract. | Business state, policies, related data, and use-case context. |
| Reuse Scope | May differ across REST, CLI, and messages. | Must be enforced across every call path able to perform that action. |

Do not interpret "input validation" to mean all checks belong in the controller. A condition may be checked early at the boundary for friendly feedback, yet if it is a business invariant, the domain must still protect that condition. For example, a transfer amount being greater than 0 can be checked with an annotation on the request, while also being protected inside a business value type so another adapter cannot construct a transfer with zero or negative amount.

## 2. Placing each check group in the right layer

### Presentation layer: protecting the transport contract

The presentation layer receives data from a specific channel and converts it into types the application understands. For a REST API, appropriate tasks here include:

- Parsing JSON, query parameters, path variables, and headers.
- Detecting malformed JSON or values that cannot convert to target types.
- Checking required fields, string length, email format, date format, or request representation bounds.
- Converting the request DTO into a use-case command.
- Translating input errors into protocol responses, such as HTTP 400.

These checks can use Bean Validation in Spring. They reject malformed data right at the boundary and provide clear error messages. However, a request DTO only represents that channel's contract. A CLI or message consumer may use different input types and will not go through the same controller.

### Application layer: checks requiring use-case context

The application layer orchestrates actions. Some conditions can only be evaluated after loading data or identifying the actor performing the action. For example:

- Does the source account belong to the logged-in customer?
- Does the caller have permission to execute the transfer use case?
- Does the target account exist in the system?
- What transfer limit applies to this transaction type and current customer?

Depending on its nature, a rule may be enforced in the domain or a domain policy/service. The application layer is responsible for supplying necessary data and context, invoking the right rules, coordinating outcomes, and managing transaction boundaries. It should not simply dump every check into one large service class.

### Business layer: protecting rules and invariants

The domain model or domain policy holds conditions that must always hold for a business concept. For example:

- The amount of a transfer transaction must be positive.
- A locked account cannot be debited.
- An account cannot spend beyond its balance if the product disallows overdraft.
- A shipped order cannot return to draft status.
- A refund slip cannot exceed the paid amount still eligible for refund.

Rules belonging to the domain must not depend on `HttpServletRequest`, `ResponseEntity`, JSON structure, or controller annotations. They must execute whether commands arrive from a REST API, CLI, message consumer, or a unit test invoking the business model directly.

### Data/infrastructure layer: protecting storage consistency

Databases can have `NOT NULL`, `UNIQUE`, `CHECK`, foreign key constraints, and locking/versioning mechanisms. These constraints protect data when multiple processes or write paths operate concurrently. They are a supplementary layer of defense and should not replace all business validation in application/domain.

For instance, a `CHECK (amount > 0)` constraint can prevent saving a transaction with a non-positive amount. Yet user-friendly error messages, deciding which accounts are permitted to transfer, and how to respond per channel must still be handled in inner layers and their corresponding adapters.

## 3. Java and Spring example: money transfer API

Suppose the API receives the following request:

~~~json
{
  "sourceAccountId": "6e9e7e1b-58d5-4a4c-aef2-6e5d5bb6a9e2",
  "targetAccountId": "d10a4b5a-93c5-4e1a-9d28-2ef71c2c8c10",
  "amount": 500000,
  "description": "Bill payment"
}
~~~

This JSON is syntactically valid and its fields can be converted to their corresponding data types. That alone does not prove the transaction is allowed. The source account might be closed, the balance might be insufficient, or the customer might have hit the daily limit.

### Checking request structure at the boundary

A request DTO can use Bean Validation to check conditions belonging to the HTTP contract:

~~~java
public record TransferRequest(
    @NotNull UUID sourceAccountId,
    @NotNull UUID targetAccountId,
    @NotNull
    @DecimalMin("0.01")
    @Digits(integer = 12, fraction = 2)
    BigDecimal amount,
    @Size(max = 140) String description
) {}
~~~

The annotations above verify field presence, that the amount lies within the representation range published by the API, and that the description is not too long. Spring MVC triggers validation when the parameter is annotated with `@Valid`:

~~~java
@RestController
@RequestMapping("/transfers")
class TransferController {
    private final TransferUseCase transferUseCase;

    TransferController(TransferUseCase transferUseCase) {
        this.transferUseCase = transferUseCase;
    }

    @PostMapping
    ResponseEntity<TransferResponse> transfer(
            @Valid @RequestBody TransferRequest request) {
        TransferCommand command = new TransferCommand(
            request.sourceAccountId(),
            request.targetAccountId(),
            request.amount(),
            request.description()
        );

        TransferResult result = transferUseCase.handle(command);

        return ResponseEntity.ok(
            new TransferResponse(result.transferId(), result.status()));
    }
}
~~~

If the JSON is malformed—for example, missing a brace or sending a string that cannot parse as a UUID—Spring cannot build the request DTO and binding fails. If the JSON parses but lacks a required field or the amount exceeds representation bounds, Bean Validation reports errors. These are HTTP contract errors; there is no need to invoke the domain to decide whether the account is allowed to transfer.

### Orchestrating the use case in the application layer

The application layer loads accounts, applies checks requiring context, invokes business behaviors, and persists results:

~~~java
public record TransferCommand(
    UUID sourceAccountId,
    UUID targetAccountId,
    BigDecimal amount,
    String description
) {}

@Service
class TransferService implements TransferUseCase {
    private final AccountRepository accounts;
    private final TransferRepository transfers;

    TransferService(
            AccountRepository accounts,
            TransferRepository transfers) {
        this.accounts = accounts;
        this.transfers = transfers;
    }

    @Override
    @Transactional
    public TransferResult handle(TransferCommand command) {
        Account source = accounts.findById(command.sourceAccountId())
            .orElseThrow(AccountNotFoundException::new);

        Account target = accounts.findById(command.targetAccountId())
            .orElseThrow(AccountNotFoundException::new);

        TransferAmount amount = new TransferAmount(command.amount());

        source.transferTo(target, amount);

        Transfer transfer = Transfer.record(
            source.id(), target.id(), amount, command.description());

        transfers.save(transfer);
        accounts.save(source);
        accounts.save(target);

        return new TransferResult(
            transfer.id().value(), transfer.status().name());
    }
}
~~~

This example illustrates responsibility boundaries; repository types and result objects are simplified. In a real system, checking whether the actor has permission to use the source account can be performed in the use case or an appropriate policy. Limit rules may require historical data and customer policies; application supplies that data to the policy and then orchestrates the outcome inside a transaction.

### Protecting rules inside the domain

The `TransferAmount` value type protects the invariant that a transfer amount must be positive:

~~~java
public record TransferAmount(BigDecimal value) {
    public TransferAmount {
        Objects.requireNonNull(value, "value");
        if (value.signum() <= 0) {
            throw new InvalidTransferAmountException();
        }
    }
}
~~~

The account object protects status and balance conditions:

~~~java
public class Account {
    private final AccountId id;
    private AccountStatus status;
    private BigDecimal balance;

    public void transferTo(Account recipient, TransferAmount amount) {
        if (status != AccountStatus.ACTIVE) {
            throw new AccountNotActiveException();
        }
        if (recipient.status != AccountStatus.ACTIVE) {
            throw new RecipientAccountNotActiveException();
        }
        if (id.equals(recipient.id)) {
            throw new SameSourceAndTargetAccountException();
        }
        if (balance.compareTo(amount.value()) < 0) {
            throw new InsufficientFundsException();
        }

        balance = balance.subtract(amount.value());
        recipient.balance = recipient.balance.add(amount.value());
    }
}
~~~

The domain does not know whether the request arrived via HTTP or a message. It knows only accounts, statuses, balances, and transfer amounts. Therefore, if a scheduled background job transfers money tomorrow, that job must still obey the same rules when calling domain behaviors.

The example assumes non-negative balances and omits currency details, rounding, concurrency locking, and double-entry bookkeeping. Real financial systems need a monetary model with explicit currency units, concurrent transaction control, and proper ledger entry recording. Those details do not alter the layering principle: business rules must be protected in the model/policy, while receiving and presenting data belong to adapters.

## 4. When does a condition need checks at both boundary and domain?

Some conditions appear in multiple places because each place protects a different contract. A transfer amount greater than 0 is a classic example:

- The DTO uses `@DecimalMin("0.01")` so the API returns an early, clear error if a caller sends zero or a negative amount.
- `TransferAmount` checks positivity again to protect the domain invariant when commands come from a CLI, message consumer, or internal code.
- The database can enforce a constraint to stop invalid data from being saved due to programming bugs or unexpected write paths.

This is not a reason to duplicate all business rules into controllers. Boundary checks should focus on format, structure, and transport contract limits. The domain remains the final authority for invariants it owns.

Some conditions look similar yet carry different meanings:

| Condition | Check at Boundary | Check Inside |
|---|---|---|
| Account ID must be a valid UUID | Yes, so the parser can convert it to a UUID type. | No need to re-check UUID syntax once a valid `AccountId` type is built; however, must verify whether the account exists. |
| Amount must be greater than 0 | Can be checked for early feedback per API contract. | Domain must enforce this because it is a transaction invariant. |
| Description at most 140 characters | Yes, if the limit is part of the request contract. | Only add the limit in domain if it is a business rule holding across all data sources. |
| Account must be active | Cannot be concluded from request syntax alone. | Domain checks status at the time the action executes. |
| User has permission to transfer from source account | Can authenticate identity at the boundary. | Use case/policy checks authorization on the specific resource and action. |
| Balance sufficient for transfer | Cannot be reliably verified from request data alone. | Domain checks against actual account state, with concurrency control. |

Avoid two extremes. If you check only in the controller, other call paths can bypass rules. If you push all HTTP formatting details into the domain, the domain becomes coupled to one channel and hard to reuse. Place the same condition in multiple layers only when each check protects a specific boundary or invariant.

## 5. Classifying errors and appropriate responses

When checks are placed in the right layers, errors can also be classified more clearly:

| Error Type | Example | Typical Detection Point | Possible Response |
|---|---|---|---|
| Syntax/parsing error | Broken JSON, unparseable UUID, wrong data type. | Presentation parser or binding. | HTTP 400. |
| Input contract error | Missing required field, string too long, amount outside representation range. | Bean Validation in presentation layer. | HTTP 400; API may return field-level errors. |
| Resource not found | Account has valid ID format but does not exist. | Application layer when loading data. | HTTP 404 if the API contract models nonexistent resources. |
| Business state conflict | Account is locked, or cancellation requested on a shipped order. | Domain or business policy. | HTTP 409 if the request conflicts with current state. |
| Business condition unmet | Transaction exceeds limit or is ineligible under policy. | Domain/policy or application orchestrating policy. | HTTP 422 or 409 depending on semantics and API contract. |
| Infrastructure error | Database unavailable, external service timed out. | Infrastructure adapter. | HTTP 5xx or retry mechanism suited to the channel. |

HTTP codes are merely how a REST adapter presents errors. A CLI may return an exit code and text message; a message consumer may retry transient errors or route unprocessable messages to a dead-letter queue. Avoid letting the domain throw `ResponseStatusException` or construct `ResponseEntity`, since those types belong to Spring Web and couple business rules to HTTP.

A `RestControllerAdvice` can translate presentation errors and business errors into a uniform API format:

~~~java
@RestControllerAdvice
class ApiExceptionHandler {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ApiError> handleInvalidRequest(
            MethodArgumentNotValidException exception) {
        return ResponseEntity.badRequest()
            .body(new ApiError("INVALID_REQUEST",
                "Invalid input data"));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ApiError> handleUnreadableMessage(
            HttpMessageNotReadableException exception) {
        return ResponseEntity.badRequest()
            .body(new ApiError("MALFORMED_REQUEST",
                "Unable to parse request body"));
    }

    @ExceptionHandler(InsufficientFundsException.class)
    ResponseEntity<ApiError> handleInsufficientFunds(
            InsufficientFundsException exception) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("INSUFFICIENT_FUNDS",
                "Account has insufficient balance"));
    }
}

record ApiError(String code, String message) {}
~~~

This is an abbreviated example; real applications should avoid leaking internal information or sensitive data in error messages. Other business errors must be mapped according to their semantics and the specific API contract. Do not lump all exceptions into HTTP 400, as doing so makes it hard for callers to distinguish a malformed request from an action disallowed by business state.

## 6. Testing each validation type at the right scope

Clear check boundaries help select the right testing scope:

- **Parser/controller tests:** send malformed JSON, invalid UUIDs, missing fields, malformed amounts, and oversized strings. Verify the adapter returns errors matching the HTTP contract and never calls the use case when the request fails conversion.
- **Domain unit tests:** construct a locked account, insufficient balance, identical source and target accounts, or non-positive amounts. Verify the domain rejects the action regardless of call source.
- **Application tests:** test nonexistent accounts, access permissions, limits, and repository/policy coordination order. Fakes or mocks can stand in for ports to focus on the use case.
- **Integration tests:** verify transactions, database constraints, and concurrency handling in a realistic environment.

For example, a domain unit test for insufficient funds can call the account behavior directly:

~~~java
@Test
void rejectsTransferWhenBalanceIsInsufficient() {
    Account source = Account.activeWithBalance(
        AccountId.newId(), new BigDecimal("100.00"));
    Account target = Account.activeWithBalance(
        AccountId.newId(), new BigDecimal("50.00"));

    assertThrows(InsufficientFundsException.class,
        () -> source.transferTo(
            target, new TransferAmount(new BigDecimal("150.00"))));
}
~~~

This test does not need to boot Spring MVC, build JSON, or connect to a database. It tests the exact rule owned by the domain. A separate controller test verifies invalid JSON or missing fields and confirms the use case is not called when the request is invalid.

If testing a domain invariant requires spinning up an HTTP server and database, the rule may be placed too far from the business model or tightly coupled to infrastructure. Conversely, if a controller contains many queries and conditional branches about account state, the presentation layer may be carrying application and domain responsibilities.

## 7. Process for deciding where to place a check

When adding a new check, follow these steps:

1. Determine whether the condition concerns data format or action validity. "Is the date in valid ISO format?" belongs to the input contract; "does the delivery date fall within the policy-allowed range?" belongs to the business.
2. Determine whether the condition depends on a protocol. If it only makes sense for JSON or CLI arguments, place it in the corresponding adapter.
3. If the condition must hold across all callers, place the authoritative rule in the domain or appropriate policy. Do not assume every actor goes through the same controller.
4. If loading data or identifying the actor is required, let the application layer supply context and orchestrate the check.
5. If consistency must be protected at the storage level, add constraints or appropriate transaction mechanisms; treat these as an extra defense layer for the business model.
6. Write tests at the scope of that responsibility, then verify the adapter maps errors according to its protocol.

A well-layered design lets readers see why a request was rejected. Malformed data is blocked at the boundary; context-dependent conditions are evaluated in the use case; invariants and business policies are protected by the domain; storage constraints reinforce consistency. When these responsibilities are cleanly separated, the system can add new communication channels while preserving critical business rules.
