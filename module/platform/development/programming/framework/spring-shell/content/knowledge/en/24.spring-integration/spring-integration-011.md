# Reusing the Same Service Across CLI, Batch, or REST When Needed

A business operation such as registering a customer, creating an order, or synchronizing data can be triggered from multiple places. Operators may run commands in Spring Shell, a batch schedule may process thousands of records, and a web application may expose a REST API for other systems.

If each interface reimplements business rules, behavior easily diverges: the CLI checks for duplicate emails while REST misses it, batch normalizes data differently from the command, or each entry point applies a different transaction boundary. The right organization is placing the use case in a shared application service and letting CLI, batch, and REST act as adapters that translate input into application types and format results for each interface.

This lesson uses Spring Shell 4.0.4 for command examples. The REST section uses Spring MVC; the batch section illustrates Spring Batch. The adapters can run together in one Spring `ApplicationContext`, or be packaged as separate applications that still invoke the same application service/module.

## 1. One business operation, multiple entry points

Suppose the application needs to register customers. The same use case can be triggered from three sources:

- CLI: an operator types `customer register --name ... --email ...`.
- REST: another system sends `POST /api/customers` with JSON.
- Batch: a job reads a file or message and registers each customer.

Dependencies should converge on the application service:

```text
                   +-------------------------+
                   | RegisterCustomerUseCase |
                   | validate business rules |
                   | apply transaction       |
                   | call repository         |
                   +------------+------------+
                                ^
             +------------------+------------------+
             |                  |                  |
       +-----+------+    +------+-------+   +------+-------+
       | Spring Shell|    | REST adapter |   | Batch adapter|
       | @Command    |    | @RestController| | Tasklet/Step  |
       +------------+    +--------------+   +--------------+
```

Each adapter handles communication with its transport. The application service executes the use case and enforces business rules. Repositories or gateways handle access to databases, files, queues, or external services.

## 2. Decoupling the application service from caller interfaces

A service must not accept `CommandContext`, `HttpServletRequest`, `StepContribution`, or terminal/web/batch-specific types. Those types belong to adapters. Services should accept an application command object and return a business-meaningful result.

Example package structure:

```text
com.example.customer
├── application
│   ├── RegisterCustomerUseCase.java
│   ├── RegisterCustomerCommand.java
│   ├── CustomerResult.java
│   └── CustomerRegistrationService.java
├── domain
│   ├── Customer.java
│   └── CustomerRepository.java
├── infrastructure
│   └── persistence
│       └── JpaCustomerRepository.java
└── adapter
    ├── cli
    │   └── CustomerCommands.java
    ├── web
    │   └── CustomerController.java
    └── batch
        └── CustomerImportTasklet.java
```

This is a reference layout. Small projects can use fewer packages while still keeping a clear boundary between command handlers/controllers/tasklets and business logic.

## 3. Declaring use case input and output

Create a command object representing the customer registration request:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public record RegisterCustomerCommand(
        @NotBlank String name,
        @NotBlank @Email String email) {
}
```

Use case results should not contain formatting specific to CLI or HTTP:

```java
import java.util.UUID;

public record CustomerResult(
        UUID id,
        String name,
        String email) {
}
```

Create an interface for the use case:

```java
public interface RegisterCustomerUseCase {

    CustomerResult register(RegisterCustomerCommand command);
}
```

This interface lets adapters depend on the behavior they need. They do not need to know whether the implementation stores customers via JPA, JDBC, or a remote service.

## 4. Putting business rules in the shared service

The implementation is a Spring bean. It receives the repository and `jakarta.validation.Validator` through constructor injection. The service validates data at the use case boundary so CLI, REST, and batch all enforce the same rules.

```java
import java.util.Locale;
import java.util.Set;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class CustomerRegistrationService implements RegisterCustomerUseCase {

    private final CustomerRepository customers;
    private final Validator validator;

    CustomerRegistrationService(
            CustomerRepository customers,
            Validator validator) {
        this.customers = customers;
        this.validator = validator;
    }

    @Override
    @Transactional
    public CustomerResult register(RegisterCustomerCommand command) {
        Set<ConstraintViolation<RegisterCustomerCommand>> violations =
                validator.validate(command);
        if (!violations.isEmpty()) {
            throw new InvalidCustomerInputException(violations);
        }

        String normalizedEmail = command.email()
                .trim()
                .toLowerCase(Locale.ROOT);

        if (customers.existsByEmail(normalizedEmail)) {
            throw new CustomerAlreadyExistsException();
        }

        Customer customer = Customer.create(
                command.name().trim(), normalizedEmail);
        Customer saved = customers.save(customer);

        return new CustomerResult(
                saved.id(), saved.name(), saved.email());
    }
}
```

`CustomerRepository`, `Customer`, and the exceptions are domain/infrastructure types. A minimal contract can look like this:

```java
import java.util.UUID;

record Customer(UUID id, String name, String email) {

    static Customer create(String name, String email) {
        return new Customer(UUID.randomUUID(), name, email);
    }
}

interface CustomerRepository {

    boolean existsByEmail(String email);

    Customer save(Customer customer);
}
```

Business exceptions can be defined concisely:

```java
import java.util.Set;
import java.util.stream.Collectors;

import jakarta.validation.ConstraintViolation;

class InvalidCustomerInputException extends RuntimeException {

    InvalidCustomerInputException(
            Set<? extends ConstraintViolation<?>> violations) {
        super(violations.stream()
                .map(v -> v.getPropertyPath() + ": " + v.getMessage())
                .collect(Collectors.joining("; ")));
    }
}

class CustomerAlreadyExistsException extends RuntimeException {

    CustomerAlreadyExistsException() {
        super("A customer with this email address already exists.");
    }
}
```

In a real project, the repository may be a Spring Data interface and `Customer` may be a JPA entity or domain aggregate. When using `Validator`, include a Bean Validation implementation such as `spring-boot-starter-validation`.

Exceptions like `InvalidCustomerInputException` and `CustomerAlreadyExistsException` are application-defined business exceptions; repository implementations can use Spring Data or another persistence adapter.

The key point is that every caller invokes `register(...)`. The CLI does not check duplicate emails itself and bypass the service; REST does not write directly to the repository; batch does not maintain a second copy of registration rules.

## 5. Transaction boundary at the use case

`@Transactional` is typically placed on the application service method representing a consistent business unit. When CLI, REST, or batch invokes this method through a Spring bean proxy, the transaction interceptor opens or joins a transaction according to propagation settings.

Points to remember:

- A transaction manager and transaction management must be configured. In Spring Boot apps with appropriate persistence dependencies, auto-configuration usually supplies the required infrastructure.
- In default proxy mode, only calls from another bean passing through the proxy receive transaction advice.
- One method in the same object calling another `@Transactional` method on itself (self-invocation) bypasses the proxy and does not start a new transaction from the annotation alone.
- Do not hold database transactions open while waiting for user input, slow external APIs, or large file processing unless necessary.
- In chunk-based batch jobs, the chunk transaction is usually the appropriate boundary; the service can join the active transaction via default `REQUIRED` propagation.

If a business operation must update multiple tables, keep it inside one clearly transactional use case. Adapters should only coordinate input/output, not open multiple separate transactions for the same business operation.

## 6. Calling the service from Spring Shell CLI

Spring Shell 4 marks command methods with `@Command` from `org.springframework.shell.core.command.annotation`. The class containing commands must be a Spring-managed bean, such as `@Component`. In Spring Boot applications, command scanning is supported by auto-configuration.

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class CustomerCommands {

    private final RegisterCustomerUseCase registerCustomer;

    CustomerCommands(RegisterCustomerUseCase registerCustomer) {
        this.registerCustomer = registerCustomer;
    }

    @Command(
        name = "customer register",
        description = "Register a new customer"
    )
    public String register(
            @Option(longName = "name", required = true) String name,
            @Option(longName = "email", required = true) String email) {

        CustomerResult result = registerCustomer.register(
                new RegisterCustomerCommand(name, email));

        return "Registered customer " + result.id()
                + " (" + result.email() + ").";
    }
}
```

Operator invocation:

```text
customer register --name "Nguyen An" --email an@example.com
```

The command examples in this lesson use Spring Shell 4 annotations (`@Command(name = ...)`, `@Option` in `org.springframework.shell.core.command.annotation`). If a project is still on Spring Shell 3.3.x, command syntax uses 3.x annotations such as `@ShellComponent`/`@ShellMethod` or `@Command(command = ...)`; never mix packages and attributes from both versions in the same source file.

The command handler only converts options into `RegisterCustomerCommand`, invokes the use case, and turns the result into a terminal message. Never pass `CommandContext` into the service or access repositories directly inside the command handler.

If script consumers need JSON or CSV formatting, the CLI adapter can expose a `--format` option; converting `CustomerResult` to text or JSON remains inside the adapter without changing registration logic.

## 7. Calling the same use case from a REST controller

The REST adapter receives HTTP requests, validates payload structure, and maps to an application command. Use dedicated request DTOs so the public API can evolve independently from internal models.

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

record RegisterCustomerRequest(
        @NotBlank String name,
        @NotBlank @Email String email) {
}

record CustomerResponse(String id, String name, String email) {
}

@RestController
@RequestMapping("/api/customers")
class CustomerController {

    private final RegisterCustomerUseCase registerCustomer;

    CustomerController(RegisterCustomerUseCase registerCustomer) {
        this.registerCustomer = registerCustomer;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public CustomerResponse register(
            @Valid @RequestBody RegisterCustomerRequest request) {

        CustomerResult result = registerCustomer.register(
                new RegisterCustomerCommand(request.name(), request.email()));

        return new CustomerResponse(
                result.id().toString(), result.name(), result.email());
    }
}
```

`@Valid` lets Spring MVC validate the request DTO before invoking the controller. The service still retains validation at the use case boundary so non-HTTP callers are protected too. Repeating format validation at the HTTP boundary and use case is intentional: the boundary rejects malformed requests early, while the application service ensures rules are never bypassed by CLI or batch.

## 8. Mapping exceptions per interface

Services should throw business-meaningful exceptions like `CustomerAlreadyExistsException` or `InvalidCustomerInputException`. Never throw `ResponseStatusException`, `CommandExecutionException`, or Spring Batch-specific types from an application service.

Each adapter maps the same exception according to its own protocol:

| Application exception | CLI | REST | Batch |
|---|---|---|---|
| Invalid input | Display fields/messages to fix | HTTP 400 with validation details | Mark record failed or skip per policy |
| Customer already exists | Report customer already exists | HTTP 409 Conflict | Record duplicate; skip or fail as required |
| Database temporarily unavailable | Show error message and reference code | HTTP 503 or appropriate error | Retry per step configuration |
| Unexpected error | Generic message, log stack trace | HTTP 500, log correlation ID | Mark job/step failed |

Example REST adapter using `@RestControllerAdvice`:

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class CustomerApiExceptionHandler {

    @ExceptionHandler(CustomerAlreadyExistsException.class)
    @ResponseStatus(HttpStatus.CONFLICT)
    ApiError customerExists(CustomerAlreadyExistsException exception) {
        return new ApiError("CUSTOMER_EXISTS", exception.getMessage());
    }

    @ExceptionHandler(InvalidCustomerInputException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    ApiError invalidInput(InvalidCustomerInputException exception) {
        return new ApiError("INVALID_CUSTOMER", exception.getMessage());
    }
}

record ApiError(String code, String message) {
}
```

With Spring Shell 4, `ExitStatusExceptionMapper` can translate exceptions into messages and `ExitStatus` for commands. The batch adapter uses step retry/skip/fail policies. All three receive the same business exceptions from the service while handling error presentation independently.

## 9. Calling the use case from Spring Batch

Spring Batch can call the same application service inside a `Tasklet`, `ItemProcessor`, or `ItemWriter`. For a small task, a `Tasklet` can coordinate a single import:

```java
import org.springframework.batch.core.step.tasklet.Tasklet;
import org.springframework.batch.core.step.StepContribution;
import org.springframework.batch.core.scope.context.ChunkContext;
import org.springframework.batch.infrastructure.repeat.RepeatStatus;
import org.springframework.stereotype.Component;

@Component
class CustomerImportTasklet implements Tasklet {

    private final CustomerImportService importer;

    CustomerImportTasklet(CustomerImportService importer) {
        this.importer = importer;
    }

    @Override
    public RepeatStatus execute(
            StepContribution contribution,
            ChunkContext chunkContext) throws Exception {
        importer.importPendingFile();
        return RepeatStatus.FINISHED;
    }
}
```

`CustomerImportService` reads each row, constructs `RegisterCustomerCommand`, and calls `RegisterCustomerUseCase.register(...)`. It does not reimplement email checks, data normalization, or customer creation rules.

For large files, use a chunk-oriented step instead of reading the entire file into memory in one tasklet. `ItemReader` reads records one by one, the processor transforms/validates structure, and the writer or application service executes the use case per chunk. Spring Batch manages transactions and checkpoints per step configuration; design retry, skip, and restart behavior according to data characteristics.

In a chunk-oriented step, `ItemWriter` receives a `Chunk` of read and processed items. The writer can invoke the application service per item or a batch use case. The writer executes inside the chunk transaction; `@Transactional` on the use case normally joins the active transaction with default `REQUIRED` propagation. Ensure the transaction manager and resources are configured to participate in the same transaction. When processing many records, avoid wrapping the entire file in one huge transaction if chunk commits/restarts are required by the job.

## 10. One shared bean inside the same ApplicationContext

If CLI, REST, and batch are all enabled in one Spring Boot application, constructor injection passes the same `RegisterCustomerUseCase` bean into all adapters. Because `@Service` beans are singletons by default, adapters within the same application context invoke the same service instance/proxy.

That does not mean all application state is automatically thread-safe to share. Singleton services should hold immutable dependencies and never store per-request data or per-user temporary state in mutable fields. Each invocation should receive data through method parameters and use local variables.

Example structure:

```text
ApplicationContext
  ├── CustomerCommands -----------+
  ├── CustomerController ---------+--> RegisterCustomerService proxy
  ├── CustomerImportTasklet -----+             |
  └── CustomerRepository ----------------------+
```

The service is shared, while input, authentication principal, output, and lifecycle of each request/job remain owned by the respective adapter.

## 11. When adapters run in separate processes

If CLI and REST are deployed as two independent applications, each process creates its own application context and bean instances. They can share source modules or an application/domain library, but they do not share the same in-memory objects.

Example:

```text
CLI process                       REST process
  ApplicationContext                ApplicationContext
    CustomerCommands                   CustomerController
    RegisterCustomerService            RegisterCustomerService
             |                                  |
             +------------ shared DB ----------+
```

When separating processes:

- Share the application service code or implement the use case under a shared contract.
- Each process has its own configuration, connection pool, and lifecycle.
- Database unique constraints are still required to enforce uniqueness when two processes register the same email concurrently.
- Never use an in-memory singleton bean as a lock or synchronization mechanism across processes.
- If network communication is needed, define an explicit API or message contract; do not attempt to share Java objects across process boundaries.

## 12. Adapter validation vs. use case validation

Validation should be placed according to meaning:

| Layer | Responsibility | Example |
|---|---|---|
| CLI/REST boundary | Syntax and input shape checks | Required options, JSON fields, date format |
| Batch reader/processor | Source record format checks | Missing columns, wrong encoding, invalid customer code |
| Application service/domain | Enforce business rules | Non-duplicate email, status allowing registration |
| Database | Enforce storage-level invariants | Unique constraints, foreign keys, not-null |

Do not rely solely on REST validation because CLI and batch may invoke the same service. Do not rely solely on UI validation because another API or job could bypass the current adapter.

## 13. Idempotency and handling repeated calls

A use case may be invoked again because a user reruns a command, a REST client retries after a timeout, or Spring Batch restarts a job. If a write operation is not idempotent, rerunning can create duplicate records or repeat side effects.

Decide according to business requirements:

- Use unique constraints on business keys such as email when uniqueness is required.
- Use idempotency keys for requests that may be retried after timeouts.
- For batch jobs, store checkpoints and record identifiers so restarts do not misprocess committed data.
- For side effects outside the database, consider outbox patterns, message keys, or idempotency-supporting APIs.
- Never assume a database transaction can roll back emails, HTTP requests, or messages already sent to external systems.

Idempotency belongs at the application/domain boundary or shared persistence layer so CLI, REST, and batch behave consistently.

## 14. Access permissions and caller context

Adapters use different authentication mechanisms. REST may use Spring Security; CLI may run under an OS account or require login; batch often uses a service account. Do not make services depend directly on `HttpServletRequest` or `SecurityContextHolder` if a use case needs to know who is performing an action.

Instead, pass an explicit actor/context when business logic requires it:

```java
record ActorContext(String actorId, String channel) {
}

record RegisterCustomerInvocation(
        RegisterCustomerCommand command,
        ActorContext actor) {
}
```

If the use case needs the actor, update the contract to accept `RegisterCustomerInvocation` instead of `RegisterCustomerCommand`, and let each adapter build the actor context from its own authentication mechanism. In real projects, you can use an abstraction like `CurrentActor` or an actor parameter on the application command. The service enforces business authorization where full context is available and never trusts an arbitrary actor ID supplied by a client.

## 15. Configuring applications with multiple adapters

Not every deployment needs all adapters enabled. You can split dependencies or configuration using profiles/conditional configuration:

- CLI deployment puts only Spring Shell and the CLI adapter on the classpath.
- REST deployment puts Spring Web and the REST adapter on the classpath.
- Batch deployment puts Spring Batch and job configuration on the classpath.
- A unified application can enable multiple adapters when operational needs warrant it.

Do not pull web or batch dependencies into the application module just to make services compile. The application module should depend only on domain abstractions and required ports; adapters/infrastructure wire up the frameworks.

If all adapters live inside the same Spring Boot application, verify component scanning so commands, controllers, tasklets, and services are all registered. In Spring Shell 4, `@Command` methods must reside in Spring beans, and Spring Boot auto-configuration supports command scanning.

## 16. Testing the service and each adapter

Decoupling services from adapters lets you test business logic without starting a terminal, web server, or batch runtime.

| Test type | Scope | What to verify |
|---|---|---|
| Application service unit test | Service + mocked repository/validator | Registration rules, normalization, duplicates, and results |
| CLI test | Command handler + mocked use case or `@ShellTest` | Options map accurately and terminal output is appropriate |
| REST MVC test | Controller + mocked use case | Routes, JSON, validation, and HTTP statuses |
| Batch step test | Tasklet/reader/writer + mocked use case | Chunks, retries, skips, restarts, and transaction policy |
| Integration test | Application context + real database or container | Bean wiring, transactions, unique constraints, and exception mapping |

An important test is invoking the same use case through multiple adapters with identical valid input and confirming the same business outcome. Adapters may return different formats, yet must never produce different registration rules.

## 17. Practices to avoid

- **Putting business logic in command handlers:** REST and batch would have to duplicate the logic.
- **Controllers calling repositories directly:** business rules get scattered across the transport layer.
- **Services accepting `CommandContext` or HTTP requests:** locks the application layer to a single interface.
- **Using static mutable state to share across adapters:** hard to test and breaks across multiple processes.
- **Instantiating services with `new` in each adapter:** bypasses Spring dependency injection, proxies, and transaction management.
- **Putting an entire file import in one giant transaction:** causes memory/lock pressure and makes restarts difficult.
- **Mapping HTTP status codes inside services:** CLI and batch become coupled to REST conventions.
- **Validating input only in adapters:** other callers can bypass validation.

## 18. Hands-on exercise

Build a `RegisterCustomerUseCase` callable from Spring Shell, REST, and Spring Batch.

Complete the following steps:

1. Create `RegisterCustomerCommand`, `CustomerResult`, and the use case interface.
2. Write `CustomerRegistrationService` to validate emails, normalize data, and persist customers.
3. Place transaction boundaries on the service method.
4. Create the `customer register` command using constructor injection.
5. Create `POST /api/customers` accepting a request DTO and calling the same use case.
6. Create a batch writer or tasklet that reads records and invokes the same use case.
7. Map exceptions to CLI messages, HTTP statuses, and batch skip/retry policies respectively.
8. Try registering the same email from two adapters and verify the database still enforces the unique constraint.
9. Run adapters in the same application context; then simulate CLI and REST in two separate processes.
10. Write unit tests for the service and dedicated tests for each adapter.

**Deliverables:** package/adapter diagram, application service, command handler, REST controller, batch component, transaction configuration, and a test suite proving all three interfaces share the same business rules.

## 19. Checklist before adding a new interface

- [ ] Use case has application-level input/output types independent of transport.
- [ ] Business rules live in the application service/domain.
- [ ] CLI, REST, and batch only handle input/output translation.
- [ ] Every adapter calls the same use case interface.
- [ ] Business validation runs regardless of which caller invokes the service.
- [ ] Transaction boundaries reside on the appropriate business method.
- [ ] Proxy semantics are understood and self-invocation with `@Transactional` is avoided.
- [ ] Business exceptions contain no HTTP status codes or command-specific types.
- [ ] Each adapter maps errors according to its own protocol.
- [ ] Batch has chunk/retry/skip/restart policies suited to data size.
- [ ] Repeatable operations are protected by idempotency/unique constraints.
- [ ] Singleton mutable state is never used to hold request data.
- [ ] Code reuse is distinguished from sharing live bean instances across processes.
- [ ] The service and each adapter are tested separately.

## References

- [Spring Shell 4.0 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell 4.0 — Command Annotation](https://docs.spring.io/spring-shell/reference/4.0-SNAPSHOT/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell 4.0 — Testing](https://docs.spring.io/spring-shell/reference/testing.html)
- [Spring Framework — Classpath Scanning and Managed Components](https://docs.spring.io/spring-framework/reference/core/beans/classpath-scanning.html)
- [Spring Framework — Using `@Transactional`](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring Framework — Spring MVC Request Mapping](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html)
- [Spring Framework — Spring MVC Validation](https://docs.spring.io/spring-framework/reference/6.2/web/webmvc/mvc-controller/ann-validation.html)
- [Spring Batch — TaskletStep](https://docs.spring.io/spring-batch/reference/step/tasklet.html)
- [Spring Batch 6 — Tasklet API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/step/tasklet/Tasklet.html)
- [Spring Batch 6 — RepeatStatus API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/infrastructure/repeat/RepeatStatus.html)
