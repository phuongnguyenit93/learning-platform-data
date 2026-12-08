# Choosing Rich Domain Model or Transaction Script When Appropriate

> Chapter: **Business Layer**

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, we learn how to organize software using layered architecture. This lesson helps you choose how to express business logic in the Business layer: using a **Rich Domain Model** when rules and states need to be protected by business objects, or using **Transaction Script** when a business process is still simple and can be expressed clearly as one procedure per use case.

Both approaches are design choices. Neither is always right for every system. The decision should be based on rule complexity, how many places reuse the behavior, how state changes, and the structural overhead the team can sustain.

## 1. What must the business layer solve?

The business layer expresses the decisions and rules that create the system's value. For example, in a banking application, rules such as non-negative balance, blocked accounts cannot transfer funds, daily transfer limits, and transaction fees belong to the business. In a retail application, rules for pricing, discounts, inventory, order status, and refund conditions also fall within this scope.

Presentation receives requests and formats responses according to the protocol. Application orchestrates a use case: loads data, invokes business behavior, saves changes, and returns results. Business/Domain executes business rules. Infrastructure handles technical details such as SQL, JPA, message brokers, or third-party APIs.

In a small application, the Application service and business service may sit close together or one class may handle multiple roles. What matters is that business rules are placed where they are easy to understand, testable, and free of unnecessary dependencies on transport protocols or storage technologies.

## 2. What is Transaction Script?

**Transaction Script** organizes business logic into procedures, typically one procedure per use case or business transaction. The procedure takes input data, loads required data, executes business steps and checks, and saves the result.

With this approach, logic usually resides inside a service or business service method. Data objects may primarily hold data and expose getters/setters. This is an accessible choice when the workflow is short, has few rules, and the sequence of operations is straightforward.

Example: transferring money from account A to account B. For a simple workflow, the service can execute the steps directly:

```java
@Service
public class TransferMoneyScript {
    private final AccountRepository accounts;

    public TransferMoneyScript(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void transfer(TransferCommand command) {
        if (command.amount().signum() <= 0) {
            throw new InvalidTransferAmountException();
        }

        AccountData source = accounts.findData(command.sourceId())
            .orElseThrow(AccountNotFoundException::new);
        AccountData target = accounts.findData(command.targetId())
            .orElseThrow(AccountNotFoundException::new);

        if (source.isBlocked() || target.isBlocked()) {
            throw new AccountUnavailableException();
        }
        if (source.balance().compareTo(command.amount()) < 0) {
            throw new InsufficientFundsException();
        }

        source.setBalance(source.balance().subtract(command.amount()));
        target.setBalance(target.balance().add(command.amount()));

        accounts.save(source);
        accounts.save(target);
    }
}
```

This is an illustrative example in which `AccountData` is a simple data object. One procedure focuses on a single goal: validate the request, fetch both accounts, update balances, and save the result. With a workflow that has few variations, readers can trace the entire logic in one place.

Transaction Script has several advantages:

- Easy to write and read when the workflow only has a few steps.
- Minimal supporting structure, suitable for CRUD features or simple data processing.
- Easy to trace a use case end-to-end because all steps sit in one method.
- Testable by supplying a fake or mock repository and verifying the outcome.

Drawbacks emerge as rules grow. If multiple scripts check account status, calculate fees, enforce limits, and verify transaction permissions, logic can be duplicated. When a rule changes, the team must locate and update every affected script. Methods can also grow long with nested branches, making it hard to distinguish shared rules from use-case-specific sequencing.

## 3. What is a Rich Domain Model?

**Rich Domain Model** places data together with its related behaviors and rules inside business objects. Objects do not merely hold state; they provide valid operations to change that state. Important invariants are protected right where the data is owned.

With the money transfer example, `BankAccount` can be responsible for validating and executing withdrawals or deposits. Callers are not allowed to assign a new balance arbitrarily:

```java
public class BankAccount {
    private final UUID id;
    private BigDecimal balance;
    private boolean blocked;

    public BankAccount(UUID id, BigDecimal openingBalance) {
        if (openingBalance.signum() < 0) {
            throw new InvalidOpeningBalanceException();
        }
        this.id = id;
        this.balance = openingBalance;
    }

    public void withdraw(BigDecimal amount) {
        requirePositive(amount);
        ensureAvailable();
        if (balance.compareTo(amount) < 0) {
            throw new InsufficientFundsException();
        }
        balance = balance.subtract(amount);
    }

    public void deposit(BigDecimal amount) {
        requirePositive(amount);
        ensureAvailable();
        balance = balance.add(amount);
    }

    private void requirePositive(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new InvalidTransferAmountException();
        }
    }

    private void ensureAvailable() {
        if (blocked) {
            throw new AccountUnavailableException();
        }
    }

    public UUID getId() { return id; }
    public BigDecimal getBalance() { return balance; }
}
```

The application service now primarily orchestrates the business objects:

```java
@Service
public class TransferMoneyService {
    private final BankAccountRepository accounts;

    public TransferMoneyService(BankAccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void transfer(TransferCommand command) {
        BankAccount source = accounts.findById(command.sourceId())
            .orElseThrow(AccountNotFoundException::new);
        BankAccount target = accounts.findById(command.targetId())
            .orElseThrow(AccountNotFoundException::new);

        source.withdraw(command.amount());
        target.deposit(command.amount());
    }
}
```

The example omits mapping and concurrency handling to focus on responsibility assignment. `BankAccount` protects withdrawal and deposit rules; the service loads both accounts and coordinates their behavior. With JPA, if both accounts are managed in the persistence context, changes can be saved via dirty checking when the transaction flushes. With other mechanisms, the repository may require an explicit save call.

When the domain model is rich, a rule used across multiple use cases can live in a shared behavior. For instance, internal transfers, loan repayments, or cash withdrawals can all call `withdraw(...)`; every caller must obey the same account invariants.

## 4. Comparing the two organizational styles

| Aspect | Transaction Script | Rich Domain Model |
|---|---|---|
| Location of logic | Procedures organized by use case | Behaviors live in appropriate entities, value objects, or domain services |
| Data objects | Usually simple, mostly holding data | Hold state and behaviors protecting invariants |
| Rule reuse | May rely on shared helper functions or risk duplication across scripts | Behavior placed in the model that owns the rule |
| Reading the flow | Trace each procedure from start to finish | Follow collaboration among objects and behaviors |
| Structural cost | Low when workflows are simple | Higher due to modeling and maintaining object boundaries |
| Suitable when | CRUD, reporting, workflows with few branches and few invariants | Many interacting rules, complex states, and behaviors reused across places |

Neither should Transaction Script be judged as inferior design nor Rich Domain Model as a mandatory maturity level. A single system can have areas with varying complexity; choosing the right organization per business area is usually more practical than forcing the entire application into one style.

## 5. When should you choose Transaction Script?

Transaction Script is usually a sensible choice when:

- The workflow has few steps and business conditions are fairly direct.
- Data is mainly created, read, updated, or deleted according to clear requests.
- Few invariants need protection across an object's lifecycle.
- Each feature has its own logic, with little behavior shared across use cases.
- The team wants to keep code compact and execution flows quickly understandable.

For example, an admin feature updating a shipping address may only need to validate format, load the customer, update address fields, and save. If there are few interdependent rules, creating a large domain model with many objects and interfaces can increase class count without commensurate benefit.

Transaction Script also fits data-import tasks, report exports, or data transformations where the focus is processing pipelines and queries rather than an object model with a rich business lifecycle. Even so, key rules such as authorization, validity, or data limits still need to be clearly placed and tested.

## 6. When should you choose Rich Domain Model?

A Rich Domain Model is usually beneficial when:

- An object has many states and can only transition according to specific rules.
- Multiple rules interact—for example, limits, fees, effective periods, permissions, and status.
- The same behavior is invoked across multiple use cases or multiple entry points.
- Business rules change frequently and need centralization to avoid inconsistent copies.
- Domain concepts need clear expression so business experts and developers can discuss them together.

For example, a bank account may have active, suspended, and closed states; multiple transaction types; daily limits; customer-tier fees; and minimum balance rules. When these rules jointly affect withdrawals, transfers, and payments, putting behavior in the account model or domain services helps preserve consistency.

A Rich Domain Model does not mean every class must have dozens of methods, nor that every field assignment must be wrapped in its own object. Create behaviors and abstractions only when they express a meaningful rule or boundary.

## 7. Do not confuse Transaction Script with database transaction

Both terms contain the word "transaction," yet they refer to two different concepts:

- **Transaction Script** is a pattern for organizing business logic: a procedure executing the steps of a use case.
- **Database transaction** is a mechanism ensuring data operations satisfy transactional properties, such as committing or rolling back together.

A Transaction Script can run inside `@Transactional`. An Application service orchestrating a Rich Domain Model can also run inside `@Transactional`. Choosing a business logic pattern does not determine whether a database transaction is needed; transaction boundaries are determined by the use case's data consistency requirements.

For example, `transfer(...)` in the Transaction Script above uses `@Transactional` so debiting and crediting commit or roll back together. In the Rich Domain Model example, the service also uses `@Transactional`, while the withdrawal and deposit rules reside in `BankAccount`.

Database transactions also do not automatically guarantee correct concurrency in all scenarios. If two requests read the same balance and then update it, the system still needs appropriate mechanisms such as optimistic locking, pessimistic locking, or conditional database updates. That is a consistency and persistence decision, independent of organizing logic as scripts or domain objects.

## 8. Combining both approaches in the same system

You do not have to pick a single style for the entire application. A system can use a Rich Domain Model for accounts and financial transactions, where many invariants must be protected, while using Transaction Script for report exports or simple configuration updates.

Even within a single use case, the Application service can be a short orchestrating procedure while delegating business decisions to a rich domain model. For instance, `TransferMoneyService.transfer(...)` is a sequential use-case method, yet it does not mutate balances itself; it calls `withdraw` and `deposit` on domain objects. That does not turn the whole system into Transaction Script in the sense that all rules live in services.

Another hybrid approach is keeping scripts for simple workflows while extracting a policy or domain service for genuinely shared rules. There is no need to build an elaborate object graph just to avoid a few conditional lines; the goal is avoiding duplication of meaningful rules and placing them with the right owner.

## 9. Signs that Transaction Script is overloaded

A script that starts short can gradually become hard to maintain. Watch for these signs:

- Multiple services duplicate the same checks for status, limits, or validity.
- A method has many interdependent branches and is hard to summarize with one clear purpose.
- Changing one rule forces edits across multiple scripts, making it easy to miss a call site.
- Data objects have many public setters, allowing state to be modified in invalid ways.
- Different use cases must manually remember the same check ordering to avoid breaking invariants.

When you see these signs, identify which object or concept actually owns the rule. Move related behavior into an entity, value object, or domain service; restrict setters so state only changes through valid behaviors; then update each script to call the new model. You do not have to convert everything at once.

Conversely, if a Rich Domain Model has numerous classes, interfaces, and forwarding layers where each class only holds a few data fields and enforces no rules, the structure may be more complex than needed. In that case, a simple script or lean service may be easier to understand and cheaper to maintain.

## 10. Testing according to the chosen organization

With **Transaction Script**, testing usually targets the whole procedure: inputs, success/failure cases, repository calls, and final state. Fakes or mocks can stand in for repositories to test the flow without a real database.

With **Rich Domain Model**, test the behaviors and invariants of entities, value objects, and domain services directly. For example, verify that an account rejects withdrawing more than its balance, rejects transactions when blocked, and updates its balance accurately on valid transactions. These tests typically do not require a Spring context or database.

In both approaches, integration tests are still needed for persistence adapters and transaction boundaries. Unit tests do not prove that JPA mapping, concurrency locking, or database rollbacks work properly. Application-level tests also verify loading data, coordinating behaviors, and saving results according to the use case.

## 11. How to make the choice

Before creating many classes or packing logic into one service, ask yourself:

1. How many rules does the workflow have, and do those rules depend on one another?
2. Which states must be protected so they cannot enter invalid conditions?
3. Which behaviors are reused across multiple use cases or entry points?
4. Does logic change frequently due to business policy?
5. Does the extra modeling overhead reduce duplication and clarify concepts?

If the workflow is simple, has few states, and has few shared rules, Transaction Script is usually sufficient. If rules are complex, states carry many invariants, and behaviors are reused in multiple places, a Rich Domain Model usually controls change better. If complexity falls in between, start with a simple structure, watch where rules repeat or become hard to control, and extract domain models right where needed.

## Takeaways

- Transaction Script organizes logic into procedures per use case; it suits simple workflows with few interacting rules.
- Rich Domain Model places state together with behaviors protecting invariants in appropriate entities, value objects, or domain services.
- `@Transactional` is a data transaction mechanism, not the definition of the Transaction Script pattern.
- Both styles can coexist in one system; Application services can still orchestrate behaviors of a rich domain model.
- Choose the organization based on business complexity, rule sharing, rate of change, and maintenance cost; no single model is mandatory for every application.
