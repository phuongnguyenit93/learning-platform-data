# Distinguishing Domain Service, Application Service, and Infrastructure Service

In a layered application, many classes may carry `Service` in their name, yet they do not necessarily do the same thing. An **application service** orchestrates a use case; a **domain service** expresses a business rule that does not naturally belong to a specific entity or value object; an **infrastructure service** provides technical capabilities such as database access, calling partner APIs, or sending emails.

Distinguishing these three service types helps place logic in the right spot. When business rules live inside a controller or an email-sending class, they become hard to reuse and test. When an application service contains every business calculation, it easily turns into a coordinator overloaded with details. When the domain model depends on JPA or an HTTP client, switching technologies directly impacts the core of the system.

Naming and package organization vary across projects. Not every application needs all three kinds of classes, and Domain-Driven Design is not a mandatory requirement for organizing a layered application. Classify based on the **actual responsibility** of the code, not merely on the `Service` suffix.

## Three types of services solve three different needs

| Service Type | Question It Answers | Primary Responsibility | Example |
|---|---|---|---|
| Application service | Which use case must the system execute and in what sequence? | Coordinate processing steps, invoke domain models and ports, manage use-case/transaction boundaries | `TransferApplicationService` |
| Domain service | Which domain concept does this business rule belong to? | Execute a rule with domain meaning that does not naturally belong to one entity/value object | `TransferPolicy` |
| Infrastructure service | How is a technical capability performed? | Connect to external systems, access storage, translate protocols, and handle technical details | `SmtpReceiptAdapter`, `JpaAccountRepository` |

The relationship can be visualized as follows:

```mermaid
flowchart TB
    C[Controller / interface] --> A[Application service<br/>Orchestrate use case]
    A --> D[Domain model and domain service<br/>Business rules]
    A --> P[Port / technical contract]
    I[Infrastructure adapter<br/>JPA, HTTP, SMTP] -. implements .-> P
    I --> E[(Database / external systems)]
```

The application service is the orchestration point. It can call a domain service to evaluate or execute a business rule, while calling through contracts to read/write data or use technical capabilities. Infrastructure adapters perform I/O. The domain model does not need to know which technologies the adapters use.

## Application service: orchestrating a use case

An application service describes an operation the system offers, such as transferring money, placing an order, registering an account, or cancelling a reservation. It typically receives a command or input DTO, retrieves needed objects via repositories, invokes domain model behaviors, requests persistence of changes, and returns a result to the presentation layer.

For a money transfer feature, the application service might execute these steps:

1. Receive the source account ID, target account ID, and amount from the request.
2. Load both accounts via the repository.
3. Call domain rules to determine whether the transfer is valid under policy.
4. Call `withdraw` and `deposit` behaviors on the account objects.
5. Request saving changes within a transaction boundary.
6. Return a transaction ID or appropriate result to the controller.

Example:

```java
@Service
class TransferApplicationService {
    private final AccountRepository accounts;
    private final TransferPolicy transferPolicy;

    TransferApplicationService(
            AccountRepository accounts,
            TransferPolicy transferPolicy) {
        this.accounts = accounts;
        this.transferPolicy = transferPolicy;
    }

    @Transactional
    public TransferResult transfer(TransferCommand command) {
        var source = accounts.findById(command.sourceAccountId())
                .orElseThrow(AccountNotFoundException::new);
        var target = accounts.findById(command.targetAccountId())
                .orElseThrow(AccountNotFoundException::new);

        var terms = transferPolicy.evaluate(
                source, target, command.amount());

        source.withdraw(terms.amount().add(terms.fee()));
        target.deposit(terms.amount());

        accounts.save(source);
        accounts.save(target);

        return new TransferResult(source.id(), target.id(), terms.amount());
    }
}
```

This is a condensed example illustrating responsibilities. Types `TransferCommand`, `TransferResult`, `AccountRepository`, and `Money` are assumed to be defined. `@Transactional` is typically placed at the application service boundary so reading state and saving both accounts are coordinated in the same database transaction. Correctness when two transactions run concurrently still requires proper mechanisms such as optimistic locking, locks, or conditional updates; the annotation alone does not solve all concurrency issues.

The application service decides the **coordination order**, but it should not contain all calculations and invariants itself. For example, whether an account has sufficient balance to withdraw should be protected by `Account.withdraw(...)`. A fee calculation policy based on multiple inputs can belong to a domain service. If the application service directly computes fees, checks every rule, and mutates individual entity fields, it is taking over domain responsibilities.

The application service is also usually where non-domain capabilities such as repositories, payment gateways, or notifications are coordinated. It can decide when to call a port, while HTTP, SQL, or SMTP details belong to adapters. For side effects that should run after commit, such as sending a receipt, an outbox or post-commit mechanism can be used to avoid sending a success notification when the persistence transaction rolls back.

## Domain service: expressing business rules

A rule should usually live inside an entity or value object if it is directly tied to that object's state. For example, `Account.withdraw(amount)` checks for a positive amount and available balance before deducting from the balance. There is no need to create an `AccountService` just to wrap a single method call on `Account`.

However, some rules involve multiple objects or a business concept that does not naturally belong to a single object. A domain service is the right fit for those rules. A domain service typically:

- Has a name expressing business language, such as a transfer policy or pricing policy.
- Is stateless or holds minimal technical state; results depend primarily on domain data passed in.
- Works with entities, value objects, and domain data types.
- Does not depend on controllers, HTTP requests, JPA entity managers, or vendor SDKs.
- Does not become a dumping ground for all logic simply because the class name contains `DomainService`.

Example of a transfer policy that must inspect source account, target account, and amount together:

```java
public final class TransferPolicy {
    public TransferTerms evaluate(
            Account source,
            Account target,
            Money amount) {

        if (source.id().equals(target.id())) {
            throw new SameAccountTransferException();
        }

        if (!source.currency().equals(target.currency())) {
            throw new CurrencyMismatchException();
        }

        if (!amount.isPositive()) {
            throw new InvalidTransferAmountException();
        }

        var fee = calculateFee(source, amount);
        return new TransferTerms(amount, fee);
    }

    private Money calculateFee(Account source, Money amount) {
        if (source.isPremium()) {
            return Money.zero(amount.currency());
        }
        return amount.multiply(new BigDecimal("0.005"));
    }
}
```

In this example, the policy needs to know both the source account and the amount to compute the fee, so it does not naturally belong to a controller or a single entity. `TransferPolicy` returns `TransferTerms`; the application service then coordinates debiting and crediting. Intrinsic invariants such as forbidding a negative account balance still must be protected inside `Account.withdraw(...)`, even if the policy already checked earlier.

Not every rule involving multiple objects requires a domain service. If it can be expressed clearly as a method on the aggregate that owns the behavior, put it on that aggregate. If the rule is just a simple data conversion, a function or value object may suffice. A domain service is useful when it represents a genuine domain concept and makes the model easier to understand.

### Should a domain service access the database or call APIs?

Normally, a domain service does not perform I/O itself. It should not open database connections, call REST APIs directly, or send emails. Those operations depend on the environment and can fail due to timeouts, connectivity, or configuration. To keep domain rules easy to test, the application service usually loads required data first and passes the necessary objects or values into the domain service.

Some designs define an abstraction on the domain side for a policy or data required by domain rules, such as a contract providing exchange rates. Even then, an adapter still performs the network access; the application still coordinates when and how broadly it is called. Consider whether external data is truly an input to a domain rule or merely an orchestration step of the use case. Avoid injecting a repository or HTTP client into a domain service out of habit.

## Infrastructure service: executing technical capabilities

An infrastructure service provides a way to execute an operation dependent on technology or environment. Examples:

- A JPA adapter implementing a repository using Spring Data JPA.
- An HTTP adapter calling an exchange-rate API or payment gateway.
- An SMTP adapter sending emails through a mail server.
- A file storage adapter writing content to object storage.
- Components supplying system clock, identifiers, or configuration info.

The core should see a contract tailored to its needs. For example, the application declares a receipt-sending port:

```java
public interface ReceiptSender {
    void send(Receipt receipt);
}
```

An infrastructure adapter implements the contract using Spring Mail:

```java
@Component
class SmtpReceiptAdapter implements ReceiptSender {
    private final JavaMailSender mailSender;

    SmtpReceiptAdapter(JavaMailSender mailSender) {
        this.mailSender = mailSender;
    }

    @Override
    public void send(Receipt receipt) {
        var message = new SimpleMailMessage();
        message.setTo(receipt.recipient());
        message.setSubject("Transaction Receipt");
        message.setText(receipt.summary());
        mailSender.send(message);
    }
}
```

`SmtpReceiptAdapter` knows how to construct and send an email using a specific library. It does not decide which transactions qualify for a receipt, what content is legally required, or when the use case is considered complete. Those decisions belong to application or domain depending on their business meaning.

A repository adapter is also an infrastructure component:

```java
@Repository
class JpaAccountRepository implements AccountRepository {
    private final SpringDataAccountRepository data;

    JpaAccountRepository(SpringDataAccountRepository data) {
        this.data = data;
    }

    @Override
    public Optional<Account> findById(AccountId id) {
        return data.findById(id.value()).map(AccountMapper::toDomain);
    }

    @Override
    public void save(Account account) {
        data.save(AccountMapper.toEntity(account));
    }
}
```

The adapter converts between the domain model and the persistence entity. In small applications, JPA entities can be shared with the business model to reduce code, provided the team understands the coupling and accepts the impact when persistence changes. Separating the two models is not an absolute requirement; it adds value when business boundaries, storage shapes, or lifecycles change independently.

## Comparison through a complete processing flow

Suppose a user requests a money transfer. A typical flow can be illustrated as follows:

```mermaid
sequenceDiagram
    actor User as User
    participant C as TransferController
    participant A as TransferApplicationService
    participant R as AccountRepository port
    participant P as TransferPolicy
    participant D as Account domain model
    participant I as JpaAccountRepository
    participant DB as Database

    User->>C: POST /transfers
    C->>A: transfer(command)
    A->>R: findById(source, target)
    R->>I: Call adapter
    I->>DB: SELECT
    DB-->>I: Account records
    I-->>A: Domain accounts
    A->>P: evaluate(source, target, amount)
    P-->>A: TransferTerms
    A->>D: withdraw() / deposit()
    A->>R: save(source, target)
    R->>I: Call adapter
    I->>DB: UPDATE
    DB-->>I: Commit
    I-->>A: Complete
    A-->>C: TransferResult
    C-->>User: HTTP response
```

The diagram separates two concerns: the application service orchestrates sequence and use-case boundaries; the domain service and entities execute domain rules. The repository port is the contract the application uses, while the JPA adapter executes queries. In source code, application depends on the contract; the adapter depends on the contract to implement it. Database query details do not appear inside the domain service.

| Scenario | Where Should It Live? | Why? |
|---|---|---|
| Receive command and load two accounts | Application service | This is a use-case step |
| Calculate transfer fee based on account tier and amount | Domain service or domain policy | Rule has business meaning and involves multiple domain inputs |
| Check that account cannot overdraw its balance | Method on `Account` | Rule protects the account's own state |
| Execute SQL query and map records | Infrastructure adapter | Depends on storage technology |
| Send email via SMTP | Infrastructure adapter | Depends on mail protocol and library |
| Decide when to send a receipt in the transfer workflow | Application service or use-case event mechanism | It is a use-case orchestration decision |

## Common misconceptions

### Putting everything into a single `XxxService` class

A class might start with a few lines of orchestration and gradually accumulate business checks, queries, DTO conversions, API calls, and email sending. At that point, the class becomes hard to change for many unrelated reasons. Separate domain-meaningful rules, use-case orchestration, and I/O by actual responsibility. Do not split a small class into many abstractions unless doing so creates useful boundaries.

### Calling a domain service an application service

A `calculateDiscount(customer, cart)` method may be a domain service if it implements the domain's discount policy. A `checkout(command)` method is typically an application service if it loads data, invokes policies, saves the order, and returns a result. Both can be stateless and both can be Spring beans; the distinguishing criterion is the meaning of the work.

### Placing business rules inside an infrastructure adapter

An adapter may translate provider error codes into application errors, convert currency formats to match a protocol, or perform technical retries. It should not decide whether a transaction is eligible for a refund under business policy or whether a customer qualifies for a promotion. Those decisions belong in domain or application depending on the rule's nature.

### Making the domain depend on Spring or persistence

Attaching `@Entity`, `@Service`, `@Transactional`, or `JpaRepository` to every class is not a requirement for having a domain model. A project may use annotations in the domain for pragmatic reasons, while recognizing that this ties the model to the framework. When you need an independent domain that is easy to unit test with plain Java, keeping annotations and adapters at the infrastructure boundary is more helpful.

## How to decide when creating a new service

Before naming the class, ask yourself:

1. **Does it orchestrate a use case?** If yes, it is usually an application service. It takes input, invokes required steps, and determines the use-case outcome.
2. **Does it execute a business rule named in domain language?** If the rule does not naturally belong to a single entity or value object, a domain service may fit.
3. **Does it connect technology or environment?** If it uses SQL, JPA, HTTP, SMTP, SDKs, the filesystem, or cloud storage, it is usually an infrastructure service/adapter.
4. **Can the rule live inside an existing entity or value object?** If yes, prefer behavior where state is owned to avoid creating pass-through services.
5. **Which side owns the contract?** Place the port on the side needing the capability; let the infrastructure adapter implement and translate technical details.

These principles are design guidelines, not rigid formulas. A small CRUD application may only need application services and repository adapters; a system with many rules may need explicit domain services; a complex integration may have many infrastructure adapters. Keep the model just sufficient to clarify responsibilities, protect rules, and aid testing.

Once you distinguish these three service types, you can read any class with a simple question: is it orchestrating **what to do**, expressing **domain rules**, or performing **how to connect technically**? The answer helps place the class in the right layer, determine dependency direction, and prevent a small change from rippling across the entire application.
