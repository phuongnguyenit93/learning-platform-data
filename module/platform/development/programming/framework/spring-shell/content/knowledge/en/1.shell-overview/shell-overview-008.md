# Separating the Command Interface from Executed Business Logic

In a Spring Shell application, a command method is the entry point that receives requests from the user. That method reads arguments, translates input data into a business call, and presents results in the terminal. When all business rules are placed directly inside the command method, the application becomes difficult to test, hard to reuse, and prone to diverging behavior between the CLI and other invocation channels.

Think of Spring Shell as an **outer communication layer** of the application. This layer is responsible for understanding command-line syntax; a separate application layer is responsible for executing the use case; the domain model holds business rules and state. Spring Dependency Injection connects those layers without forcing business logic to depend on Spring Shell APIs.

## Responsibility boundaries

A command typically spans the following responsibilities:

| Component | Responsibility | Example |
| --- | --- | --- |
| Command interface (CLI adapter) | Declaring command name, options, arguments, default values; converting input; displaying terminal-friendly output and messages | `reservation reserve --route HN-DN --seats 2` |
| Application layer (application service) | Executing a use case, coordinating components, defining transaction boundaries, and returning structured results | Reserving seats on a route |
| Business domain (domain) | Enforcing invariants, checking business rules, and performing valid state transitions | Preventing booking fewer than one seat or exceeding remaining capacity |
| Infrastructure | Providing access to databases, external services, or storage systems | Saving a reservation via a repository |

The call flow goes from the command interface into the use case. The use case coordinates the business domain and infrastructure access ports:

```mermaid
flowchart LR
    U[Terminal user] --> CLI[Spring Shell command]
    CLI --> UC[Use-case interface]
    UC --> APP[Application service]
    APP --> DOMAIN[Domain model and rules]
    APP --> PORT[Repository port]
    PORT --> DB[Persistence adapter]
```

The diagram shows the execution flow. In terms of source code dependencies, the application layer should work against the required interfaces; persistence adapters implement those interfaces. The application layer does not need to know whether the command was invoked from a terminal, a REST API, or a background process.

### The command interface handles interaction only

Appropriate tasks inside the command interface include:

- Naming the command and adding descriptions so Spring Shell help can introduce usage.
- Declaring options, arguments, default values, and input data types.
- Converting parsed input into a use-case request.
- Formatting structured results into readable terminal output.
- Translating known business errors into concise messages and appropriate exit codes.

Tasks such as pricing calculations, checking authorization to perform an operation, verifying capacity, updating state, or writing data belong to the application and domain layers. These rules should not be placed inside methods annotated with `@ShellMethod`.

## Example: extracting a reservation command into a use case

Suppose the CLI provides a command to reserve seats on a route. The user invokes:

```text
reservation reserve --route HN-DN --seats 2
```

The command receives a route code and a seat count. Rules checking whether the route exists, whether enough seats remain, and recording the reservation must execute in the business layer. You can define the use-case contract using types independent of Spring Shell:

```java
public record ReserveSeatsRequest(String routeCode, int seats) {}

public record ReservationResult(
        String reservationCode,
        String routeCode,
        int reservedSeats,
        int remainingSeats) {}

public interface ReserveSeatsUseCase {
    ReservationResult reserve(ReserveSeatsRequest request);
}
```

`ReserveSeatsRequest` describes the data required by the use case. `ReservationResult` describes the outcome so the calling adapter can decide how to present it. The `ReserveSeatsUseCase` interface forms the boundary between caller and implementation. These types do not need to import any Spring Shell annotations or classes.

The application layer implements the contract and coordinates domain objects with repositories:

```java
@Service
public class ReserveSeatsService implements ReserveSeatsUseCase {

    private final RouteRepository routes;
    private final ReservationRepository reservations;

    public ReserveSeatsService(
            RouteRepository routes,
            ReservationRepository reservations) {
        this.routes = routes;
        this.reservations = reservations;
    }

    @Override
    @Transactional
    public ReservationResult reserve(ReserveSeatsRequest request) {
        Route route = routes.findByCode(request.routeCode())
                .orElseThrow(() -> new RouteNotFoundException(request.routeCode()));

        // The domain model checks seat count and capacity before mutating state.
        route.reserve(request.seats());

        Reservation reservation = Reservation.create(
                route.getCode(), request.seats());
        reservations.save(reservation);

        return new ReservationResult(
                reservation.getCode(),
                route.getCode(),
                request.seats(),
                route.getAvailableSeats());
    }
}
```

In this example, `RouteRepository` and `ReservationRepository` are interfaces used by the application layer; infrastructure adapters provide implementations for reading and writing data. `Route.reserve(...)` enforces route invariants, such as rejecting invalid seat counts or counts exceeding capacity. `RouteNotFoundException` and similar domain errors represent business conditions that the caller can handle. `@Transactional` sets a transaction boundary around updating the route and saving the reservation; if a step fails, the transaction mechanism can roll back changes within the same transaction.

The Spring Shell interface now only converts arguments into a request, invokes the use case, and formats the result:

```java
@ShellComponent
public class ReservationCommands {

    private final ReserveSeatsUseCase reserveSeats;

    public ReservationCommands(ReserveSeatsUseCase reserveSeats) {
        this.reserveSeats = reserveSeats;
    }

    @ShellMethod(
            key = "reservation reserve",
            value = "Reserve seats on a route")
    public String reserve(
            @ShellOption(value = "--route", help = "Route code") String routeCode,
            @ShellOption(value = "--seats", help = "Number of seats to reserve") int seats) {

        ReserveSeatsRequest request = new ReserveSeatsRequest(routeCode, seats);
        ReservationResult result = reserveSeats.reserve(request);

        return "Reserved " + result.reservedSeats()
                + " seats on route " + result.routeCode()
                + ". Reservation code: " + result.reservationCode()
                + ". Remaining seats: " + result.remainingSeats();
    }
}
```

This example uses Spring Shell's familiar annotation model with `@ShellComponent`, `@ShellMethod`, and `@ShellOption`. Package names or certain declaration details may vary by Spring Shell version; the architectural boundary stays the same: the command adapter invokes an application contract via constructor injection.

### What happens when an error occurs?

Suppose the route does not exist or there are not enough seats available. The business layer throws a meaningful exception, such as `RouteNotFoundException` or `SeatsUnavailableException`. The CLI adapter can catch known error types at the command boundary to display an understandable message. For unexpected errors, the application should log the failure and let the global error-handling mechanism determine the response content.

Error messages and exit codes are related but distinct concerns. A string like `Not enough seats available` helps the user understand the issue; a non-zero exit code lets scripts or processes invoking the CLI detect that the command failed. Configure the exception-handling and exit-code mapping mechanism of your Spring Shell version so expected business errors return an appropriate code. Avoid catching `Exception` or `Throwable` and returning a plain message string as if the command succeeded, as doing so can mask failures and mislead scripts about the outcome.

Do not require the application layer to print directly to the terminal or set the process exit code itself. The application layer returns results or raises meaningful errors; the adapter decides how to represent them in the CLI environment.

## Why is this separation useful?

**Reusable business logic.** The same `ReserveSeatsUseCase` can be called from another Spring Shell command, a REST controller, a background scheduler, or an automated workflow. Each adapter has its own way of receiving input and returning output, yet all share the same reservation rules.

**Focused testing.** You can test `ReserveSeatsService` with unit tests and fake repositories without launching a terminal or parsing command lines. Cases such as nonexistent route, invalid seat count, sold-out route, and successful booking are verified directly. A separate test suite verifies command names, options, input conversion, and displayed output using the testing support for your project's Spring Shell version.

**Interface changes have minimal impact on business logic.** You can rename commands, add aliases, adjust formatting, or add a script execution mode without modifying reservation rules. Conversely, when business rules change, all adapters receive the new behavior through the same use case.

**Reduced duplication and drift.** If each command checks capacity and updates data independently, two commands can end up implementing the same rule differently. Keeping rules in one place preserves consistent behavior.

## Signs that boundaries are breaking down

| Sign | Problem | How to adjust |
| --- | --- | --- |
| A `@ShellMethod` method directly queries repositories, computes values, and updates multiple objects | The command interface is taking over the use case | Move orchestration into an application service |
| A service imports `ShellContext`, `ShellOption`, or calls terminal APIs | Business logic depends on CLI interaction mechanics | Pass plain requests and return structured results |
| Multiple commands duplicate the same business check | Rules easily drift apart when edited | Move the rule into the domain or a shared use case |
| A service calls `System.out.println` to report results | Adapters cannot choose how to present output | Return data or throw meaningful exceptions |
| A command catches all exceptions and returns a success-style message | Scripts may receive the wrong exit code and errors get hidden | Classify expected errors, and map messages and exit codes explicitly |

There is no need to create extra layers just to forward a trivial call. For a purely presentational command with no business rules and no reuse need, the command method can stay concise. Introduce a dedicated use case when an operation involves business rules, coordinates multiple components, mutates state, requires transactions, or is invoked from multiple places.

## How to apply this when developing new commands

1. Describe the operation the user wants to accomplish, independent of terminal syntax.
2. Define the request, result, and business errors the operation can produce.
3. Put rules and invariants in the business domain; put orchestration in the application service.
4. Declare the Spring Shell command to accept arguments, build the request, invoke the use case, and present the result.
5. Test the use case independently, then write integration tests for the command to verify syntax and terminal experience.
6. Verify both error messages and exit codes when running interactively and when invoked from scripts.

When an operation is separated this way, Spring Shell stays focused on its command-line communication role while business logic can evolve and be tested independently. This forms the foundation for expanding a CLI application with more commands, automated execution modes, or additional adapters without duplicating business rules.
