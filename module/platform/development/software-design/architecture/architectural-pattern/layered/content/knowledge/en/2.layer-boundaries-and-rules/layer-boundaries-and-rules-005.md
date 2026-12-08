# Distinguishing Runtime Call Direction from Source-Code Dependency Direction

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module — **Learning to Organize Software with Layered Architecture**, in the **Layer Boundaries and Rules** chapter. When reading a layered system, two separate questions must be answered: at runtime, which component calls which; and to compile, which component's source code needs to know which types or modules. These two directions are related, but they do not necessarily coincide.

## 1. Two Kinds of Direction to Distinguish

**Runtime call direction** describes the flow of control between objects or components in a specific scenario. Arrows go from the initiator of the call to the receiver of the call. You can observe this direction through call stacks, breakpoints, traces, or sequence diagrams.

**Source-code dependency direction** describes the relationship required for source code to compile and link. A class depends on the types it declares in imports, field types, parameters, return types, superclasses, implemented interfaces, or APIs it uses. Dependency arrows go from the source code needing a type to the place defining that type. You can observe this direction through package imports, module structure, class declarations, and build configuration.

| Perspective | Runtime Call Direction | Source-Code Dependency Direction |
|---|---|---|
| Question | Who calls whom during an execution? | Which source code needs to know which type/API to compile? |
| Evidence | Call stack, trace, breakpoint, sequence diagram | Imports, fields, parameters, `implements`, module dependencies |
| Arrow | Caller → callee | Consumer of type → definer of type |
| Timing | When a specific execution flow takes place | During compilation, type checking, or module builds |

For example, a service can invoke a method through the **DonHangRepository** interface. At runtime, the object receiving the call might be **JpaDonHangRepository**. Yet the service's source code only needs to depend on the **DonHangRepository** interface; it does not need to import the JPA implementation class. This is the key reason the two graphs can point in different directions at a boundary.

## 2. Example Order Creation Flow in Spring

Suppose an application receives an HTTP request to create an order, applies business rules, and saves the order to the database. One way to split responsibilities might include:

- **Presentation:** **DonHangController** receives the HTTP request, converts input data into a command, and formats the HTTP response.
- **Application:** **TaoDonHangUseCase** describes the operation provided by the application; **TaoDonHangService** orchestrates the use case.
- **Domain:** **DonHang** holds the state and business rules of the order.
- **Data access / Infrastructure:** **DonHangRepository** is the storage contract required by application; **JpaDonHangRepository** translates that contract into concrete JPA operations.

This is an illustrative organization, not a mandate that every system must have exactly four layers or use DDD. A small application can combine some responsibilities; what matters is that boundaries and dependency rules are clearly defined.

### Call Direction at Runtime

In this example, Spring injects implementations into constructors. When a request arrives, the main call flow proceeds as follows:

~~~mermaid
sequenceDiagram
    participant Client as HTTP Client
    participant Controller as DonHangController
    participant Service as TaoDonHangService
    participant Adapter as JpaDonHangRepository
    participant JPA as Spring Data JPA
    participant DB as Database

    Client->>Controller: POST /don-hang
    Controller->>Service: tao(command)
    Note over Controller,Service: Call is declared through TaoDonHangUseCase
    Service->>Adapter: save(donHang)
    Note over Service,Adapter: Call is declared through DonHangRepository
    Adapter->>JPA: save(entity)
    JPA->>DB: INSERT / UPDATE
    DB-->>JPA: Save result
    JPA-->>Adapter: Saved entity
    Adapter-->>Service: Completed
    Service-->>Controller: DonHangId
    Controller-->>Client: HTTP 201 Created
~~~

The arrow from application to persistence in the diagram represents the call direction at runtime. The service calls a method on the repository reference it received. The actual object behind that reference is **JpaDonHangRepository**, because Spring selected and injected the matching bean. Return values travel back up through the calls.

### Dependency Direction in Source Code

Contracts are placed on the side that needs to use them. Abbreviated example:

~~~java
// application/TaoDonHangUseCase.java
public interface TaoDonHangUseCase {
    DonHangId tao(TaoDonHangCommand command);
}
~~~

~~~java
// application/DonHangRepository.java
public interface DonHangRepository {
    void save(DonHang donHang);
}
~~~

The service depends on the contracts required by application:

~~~java
// application/TaoDonHangService.java
@Service
public class TaoDonHangService implements TaoDonHangUseCase {
    private final DonHangRepository repository;

    public TaoDonHangService(DonHangRepository repository) {
        this.repository = repository;
    }

    @Override
    @Transactional
    public DonHangId tao(TaoDonHangCommand command) {
        DonHang donHang = DonHang.tao(command);
        repository.save(donHang);
        return donHang.id();
    }
}
~~~

The infrastructure adapter implements the contract and uses storage technology:

~~~java
// infrastructure/persistence/JpaDonHangRepository.java
@Repository
public class JpaDonHangRepository implements DonHangRepository {
    private final SpringDataDonHangJpaRepository jpa;

    public JpaDonHangRepository(SpringDataDonHangJpaRepository jpa) {
        this.jpa = jpa;
    }

    @Override
    public void save(DonHang donHang) {
        jpa.save(DonHangEntity.from(donHang));
    }
}
~~~

The controller also depends on the application contract:

~~~java
// presentation/web/DonHangController.java
@RestController
public class DonHangController {
    private final TaoDonHangUseCase useCase;

    public DonHangController(TaoDonHangUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping("/don-hang")
    public ResponseEntity<Void> tao(@RequestBody TaoDonHangRequest request) {
        DonHangId id = useCase.tao(request.toCommand());
        URI location = URI.create("/don-hang/" + id.value());
        return ResponseEntity.created(location).build();
    }
}
~~~

From these declarations, the source-code dependency direction can be represented as follows:

~~~mermaid
flowchart TD
    C[DonHangController] -->|uses| U[TaoDonHangUseCase]
    S[TaoDonHangService] -->|implements| U
    S -->|uses| R[DonHangRepository]
    A[JpaDonHangRepository] -->|implements| R
    A -->|uses| J[SpringDataDonHangJpaRepository]
~~~

Read the arrows in this diagram as: the class at the tail of the arrow needs to know the contract or API at the head of the arrow. Because **JpaDonHangRepository** declares **implements DonHangRepository**, the adapter's source code must know the **DonHangRepository** interface. The compile-time dependency direction therefore runs from the adapter toward the interface. The interface does not need to import or know the concrete JPA class name.

The two diagrams describe two different things:

- **At runtime:** **TaoDonHangService** calls the **JpaDonHangRepository** object through a reference of type **DonHangRepository**.
- **In source code:** **TaoDonHangService** depends on **DonHangRepository**; **JpaDonHangRepository** also depends on **DonHangRepository** in order to implement that contract.

An interface does not persist data on its own. It only defines valid calls. Java's polymorphism dispatches the call to the method on the actual class being referenced. Spring helps create and wire beans; constructor injection makes dependency requirements explicit in source code. If multiple beans implement the same interface, the application needs a clear selection rule, such as **@Qualifier** or bean configuration.

## 3. Why Can the Two Directions Differ?

This difference typically arises when applying the **Dependency Inversion Principle (DIP)**. This principle encourages stable application policies to depend on abstractions they need, while technical details implement those abstractions. In the example:

1. Application defines **DonHangRepository** because the use case needs order-saving capability.
2. Infrastructure writes **JpaDonHangRepository** to satisfy that contract.
3. The adapter depends on the interface to compile; application only depends on the interface.
4. At runtime, the service still calls the repository, and the call is dispatched to the injected adapter.

As a result, replacing JPA with another persistence approach may only require replacing the adapter and bean wiring configuration, provided the contract application needs remains unchanged. Application does not have to import **EntityManager**, **JpaRepository**, or a concrete adapter class just to ask for an order to be saved.

Wiring implementations is typically done at the **composition root**—where application components are instantiated or configured. In Spring Boot, component scanning and dependency injection can handle most of this through **@Service**, **@Repository**, and constructor injection. Configuration must still ensure the right bean matches each interface.

Do not conclude that every call must point inward, or that every dependency in every architecture must be inverted. Valid dependency directions depend on the layer rules chosen by the team. What must be preserved is that those rules are explicit and consistent. If application directly instantiates **new JpaDonHangRepository(...)** or declares a field with the concrete JPA class, it has acquired a source-code dependency on infrastructure; at that point, the benefit of separating contract from implementation diminishes.

## 4. When Do the Two Directions Coincide?

In a simpler design, a service can depend directly on a concrete DAO class:

~~~java
public class TaoDonHangService {
    private final JdbcDonHangDao dao;

    public TaoDonHangService(JdbcDonHangDao dao) {
        this.dao = dao;
    }

    public void tao(DonHang donHang) {
        dao.insert(donHang);
    }
}
~~~

Here, the service calls **JdbcDonHangDao** at runtime and the service's source code also depends directly on the **JdbcDonHangDao** type. Both directions point from the service to the DAO. This approach can be suitable for small applications unlikely to change or where an abstraction does not yet yield sufficient benefit. In return, the service is more tightly coupled to a specific technology or implementation, and testing often requires substituting the dependency in a harder way.

Therefore, seeing call direction and dependency direction coincide is not automatically wrong. Nor is inverting every dependency automatically a better architecture. Weigh the likelihood of change, module boundaries, testing needs, and the cost of maintaining abstractions. An interface is useful when it expresses a meaningful contract at a boundary; creating an interface for every class just to multiply types can make a design needlessly verbose.

## 5. How to Inspect Both Directions in a Project

When investigating a specific request, trace the **runtime call direction**:

1. Start from the entry point, such as a controller or message listener.
2. Use breakpoints, call stacks, or traces to determine the next method invoked.
3. When a call passes through an interface, check the actual runtime class of the object receiving the call.
4. Follow through to adapters, drivers, or external clients; note return paths and error handling as well.

When evaluating architectural boundaries, trace the **source-code dependency direction**:

1. Inspect imports, fields, constructor parameters, method signatures, and `extends`/`implements` relationships.
2. Check which packages or modules require which modules in the build configuration.
3. With dependency injection, identify which layer declares the interface, where the implementation resides, and what mechanism wires the bean.
4. Compare those dependencies against the project's layer rules. For instance, is domain allowed to import Spring/JPA; does application depend on web frameworks or concrete persistence classes?

In Spring, a controller receiving **TaoDonHangUseCase** via its constructor shows that the controller's source-code dependency is the interface. To know which implementation is running, locate the beans implementing that interface and check configuration, profiles, qualifiers, or conditional bean rules. Reading only the interface name in the constructor is not enough to determine the runtime object's class.

Testing also helps verify boundaries. You can test **TaoDonHangService** with a fake implementation of **DonHangRepository**, test the controller with a mock **TaoDonHangUseCase**, and integration-test **JpaDonHangRepository** against a test database. These tests verify contracts and behavior at different boundaries; they do not replace checking dependencies between packages or modules. If architectural rules need enforcement, tools like ArchUnit can verify that the domain package does not import infrastructure packages, or that application does not depend on web packages.

## 6. Common Misconceptions

- **Seeing a service call down to the database and concluding the service has a source-code dependency on the database.** Runtime calls can go through an interface and adapter; inspect the types the service actually declares.
- **Seeing a service import only an interface and concluding the interface is the executing object.** The interface describes the contract; the runtime object is an instance of a concrete class.
- **Assuming dependency injection eliminates dependencies.** DI changes how implementations are supplied, yet the class's dependencies remain visible through the types requested in its constructor or fields.
- **Reading call-graph arrows as dependency-graph arrows.** Every diagram should label its arrow type; otherwise readers easily misinterpret it.
- **Assuming dependency direction must always be inverted.** This is a design choice based on system boundaries and policies, not a mechanical formula applied to every class.

## 7. Takeaways for Layered Design

Before concluding whether an architecture adheres to layering, write down two separate rules: which components may call which components at runtime, and which layer's source code may depend on which layers or abstractions. Then verify both with appropriate evidence: traces/call stacks for runtime flow; imports, type declarations, and module configurations for dependencies.

A system can allow application to call a storage adapter at runtime while keeping application source code aware only of the interface it needs. That is one way to combine layered architecture with dependency inversion. A design is solid when its rules are deliberately chosen, clearly justified, verifiable, and aligned with the system's scale and rate of change.
