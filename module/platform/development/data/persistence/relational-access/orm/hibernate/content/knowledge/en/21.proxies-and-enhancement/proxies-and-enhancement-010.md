# Preventing Serialization, Debuggers, Logs, or toString from Inadvertently Loading the Entire Graph

## 1. Why Can One Log Line Emit Dozens of SQL Statements?

Hibernate ORM typically uses lazy loading so associations are loaded only when the application genuinely needs the data. An entity may hold proxies or persistent collections instead of the entire object graph immediately upon querying.

Example:

```java
Department department = session.find(Department.class, 10L);

// The employees collection may still be uninitialized.
log.debug("Department: {}", department);
```

If `Department.toString()` iterates `employees`, the log line can initialize the collection. If each Employee in turn references Department, Project, or Task, printing the object can continue traversing deeper into the graph.

Actors that seem purely observational can also invoke getters:

- Java serialization or JSON serializers.
- Jackson converting an entity into a response.
- A debugger displaying an object, expanding property trees, or evaluating expressions.
- A logger formatting messages and calling `toString()`.
- Lombok generating `toString()`, `equals()`, or `hashCode()` from fields.
- IDEs, template engines, or mapping libraries auto-introspecting beans.

Consequences can include N+1 SELECTs, loading the entire graph, `LazyInitializationException`, `StackOverflowError`, increased memory/latency, and data leaks in logs or JSON.

The goal is to ensure observing an entity **does not unintentionally alter data-loading behavior**. You need to understand how proxies and enhancement work, which operations trigger lazy loading, how to design `toString`/logging/DTOs, and how to verify actual SQL.

## 2. How Do Lazy Proxies and Persistent Collections Work?

### 2.1. Proxies for To-One Associations

Example:

```java
@Entity
public class Employee {
    @Id
    private Long id;

    private String fullName;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "department_id")
    private Department department;
}
```

When loading Employee, Hibernate can assign a proxy to Department. The proxy holds the needed identifier and defers loading Department's state until the application accesses an attribute needing data.

```text
Employee#501 loaded
        |
        +-- id = 501
        +-- fullName = "An"
        +-- department = proxy Department#10
                                  |
                                  | access attribute needing initialization
                                  v
                           SELECT departments ...
```

Not every method called on a proxy necessarily initializes the target. Certain operations retrieving the identifier can be served by Hibernate without loading the whole entity, depending on proxy, access strategy, and version. **Do not assume ID getters are always SQL-free without verifying the specific mapping.**

### 2.2. Persistent Collections for To-Many

With:

```java
@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
private List<Employee> employees = new ArrayList<>();
```

Hibernate typically manages the collection via a wrapper such as a persistent collection. The wrapper tracks initialized state and coordinates loading data when the collection is accessed.

Operations that usually initialize the collection:

```java
department.getEmployees().size();
department.getEmployees().isEmpty();
department.getEmployees().iterator();
department.getEmployees().get(0);
department.getEmployees().stream().count();
```

Details may differ for extra-lazy collections or specific mappings. Practical rule: when collection contents are needed, Hibernate typically must load the collection or execute an equivalent query.

### 2.3. Bytecode Enhancement and Lazy Attributes

Hibernate can use bytecode enhancement to inject logic tracking field access, dirty tracking, and lazy attribute loading. With enhancement, certain lazy attributes can be loaded when fields are accessed without needing traditional subclass proxies.

Enhancement does not render serializers, debuggers, or loggers harmless. When a tool reads an intercepted attribute, Hibernate can still execute a load. Proxies and enhancement differ in how access is detected, yet **observing lazy values can still trigger database I/O**.

### 2.4. LAZY Is Not a "Zero SQL" Guarantee

`FetchType.LAZY` permits the provider to defer loading data. It does not mean getters never emit SQL, collections can be read after the Session closes, serializers will skip associations, or debuggers can expand object graphs without affecting Hibernate.

Treat proxies and persistent collections as **objects with behavior**, not POJOs already holding all data.

## 3. Bidirectional Entity Graphs Can Recurse on Themselves

Department example:

```java
@Entity
public class Department {
    @Id
    private Long id;
    private String name;

    @OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
    private List<Employee> employees = new ArrayList<>();

    @Override
    public String toString() {
        return "Department{" +
            "id=" + id +
            ", name='" + name + '\'' +
            ", employees=" + employees +
            '}';
    }
}
```

Employee:

```java
@Entity
public class Employee {
    @Id
    private Long id;
    private String fullName;

    @ManyToOne(fetch = FetchType.LAZY)
    private Department department;

    @Override
    public String toString() {
        return "Employee{" +
            "id=" + id +
            ", fullName='" + fullName + '\'' +
            ", department=" + department +
            '}';
    }
}
```

When calling `System.out.println(department)`, the call chain can become:

```text
Department.toString()
  -> employees.toString()
      -> Employee.toString()
          -> department.toString()
              -> employees.toString()
                  -> ...
```

Beyond initializing collections, this chain can loop infinitely and throw `StackOverflowError`. If proxies invoke getters leading to queries, printing the object can also drag along SQL.

**Do not include bidirectional associations in an entity's `toString()`.** A safer approach is displaying only the identifier and a few meaningful scalar fields.

## 4. Designing a Safe toString() for Entities

An entity `toString()` typically serves concise logging/debugging, not exporting the entire object graph.

```java
@Entity
public class Department {
    @Id
    private Long id;

    private String code;
    private String name;

    @OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
    private List<Employee> employees = new ArrayList<>();

    @Override
    public String toString() {
        return "Department{" +
            "id=" + id +
            ", code='" + code + '\'' +
            ", name='" + name + '\'' +
            '}';
    }
}
```

The example uses only scalar fields on the instance. It does not invoke association getters, iterate collections, or depend on an open Session.

Principles:

- Include only small, non-sensitive, non-lazy scalar fields in `toString()`.
- Do not include collections, to-one associations, or referenced entities in the string.
- Do not call utility methods that may traverse the graph.
- Avoid printing BLOBs, JSON documents, or long text.
- Do not print passwords, tokens, secrets, payment data, or unnecessary personal data.
- Do not assume the identifier is always present; transient entities may not have an assigned ID yet.

### Should You Call the ID Getter Inside toString()?

With many mappings, the identifier can be read from a proxy without initializing the target, yet behavior depends on proxy, access strategy, and provider. If you need to ensure `toString()` emits no SQL, use an identifier representation verified against your actual mapping/version. Do not access associations merely to print a related entity's name.

## 5. Lombok @Data and @ToString Can Inadvertently Traverse Associations

`@Data` typically generates getters/setters, `toString()`, `equals()`, `hashCode()`, and constructors per Lombok rules. Generated methods may include association fields. If an entity has lazy collections or bidirectional relationships, calling them can initialize associations, access proxies, or recurse.

Do not place `@Data` by default on Hibernate entities.

### 5.1. Use Explicit Inclusion for toString

```java
import lombok.ToString;

@Entity
@ToString(onlyExplicitlyIncluded = true)
public class Department {

    @Id
    @ToString.Include
    private Long id;

    @ToString.Include
    private String code;

    @ToString.Include
    private String name;

    @OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
    private List<Employee> employees = new ArrayList<>();
}
```

`onlyExplicitlyIncluded = true` puts only fields/methods annotated with `@ToString.Include` into the string. This is a clearer allow-list than including everything and remembering to exclude each association.

Another approach is `@ToString.Exclude` on associations, though explicit inclusion is usually easier to control when an entity has many fields.

### 5.2. Be Careful with @EqualsAndHashCode as Well

`equals()` and `hashCode()` can be called when adding entities to a `HashSet`, using them as `HashMap` keys, comparing entities, or when frameworks check equality. If auto-generated methods traverse associations, they can initialize lazy state or cause loops.

Hash codes are also dangerous if fields participating in hashing change after the object is placed in a hash collection. Define an equality strategy fitting entity identity; do not use entire relationships for equality just because Lombok can generate the code.

### 5.3. A Cautious Lombok Configuration

```java
@Getter
@Setter
@ToString(onlyExplicitlyIncluded = true)
@EqualsAndHashCode(onlyExplicitlyIncluded = true)
@Entity
public class Department {

    @Id
    @ToString.Include
    @EqualsAndHashCode.Include
    private Long id;

    @ToString.Include
    private String code;

    @OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
    private List<Employee> employees = new ArrayList<>();
}
```

This is merely an allow-list field example, **not a universal equality strategy**. With generated IDs, two transient entities with `id = null` may be treated as equal under simple ID comparison. Design `equals`/`hashCode` for transient/managed/detached lifecycles and proxy semantics; many projects hand-write these methods to control these edge cases.

## 6. Logging: Distinguishing Lazy Initialization and Eager Argument Evaluation

Logging has two noteworthy moments:

1. Java evaluates expressions passed to the logger.
2. The logging framework formats the message and calls `toString()` if needed.

### 6.1. String Concatenation Always Evaluates First

```java
log.debug("Department: " + department);
```

Java must construct the string before calling `debug()`. Therefore `department.toString()` can be called **even when DEBUG is disabled**.

### 6.2. Parameterized Logging Defers Formatting When the Level Is Off

```java
log.debug("Department: {}", department);
```

With SLF4J and compatible backends, if DEBUG is disabled, the logger usually skips formatting the message and avoids calling `toString()` on arguments. This avoids formatting overhead.

Yet when DEBUG is enabled, the logger needs an object representation and can call `toString()`. If that method traverses associations, lazy loading still occurs.

### 6.3. Argument Expressions Still Run Immediately

```java
log.debug("Employee count: {}", department.getEmployees().size());
```

Even with DEBUG disabled, Java must still evaluate `department.getEmployees().size()` before calling the logger. The collection can be initialized and SQL can run.

Parameterized logging **does not defer evaluating arbitrary Java expressions**. It only defers message formatting when the logger level is disabled.

### 6.4. Safer Logging

```java
log.debug(
    "Department id={}, code={}",
    departmentId,
    departmentCode
);
```

Prefer scalar values already available from commands, DTOs, or projections. Avoid passing entity graphs to loggers if `toString()` is not controlled.

Some logging APIs support suppliers/lambdas to defer message creation. A supplier only defers code inside the lambda; if that code accesses associations, lazy loading still occurs when the lambda runs.

## 7. Debuggers Can Invoke Getters Without Developer Intent

Many IDEs have automatic object-display features:

- Evaluating `toString()` to show objects in Variables.
- Automatically calling getters to build bean/property views.
- Rendering collections by calling `size` or `iterator`.
- Expanding association nodes in object trees.
- Evaluating watch expressions.

If the debugger automatically calls `department.getEmployees()`, Hibernate can initialize the collection. Expanding an Employee node shows Department again, creating a deeper access chain.

Signs:

- The application runs normally without a debugger attached, yet slows down while debugging.
- SQL appears right after expanding an object in Variables.
- A collection flips from uninitialized to initialized after inspection.
- `LazyInitializationException` appears when the IDE calls a getter on a detached proxy.

Mitigation:

- Disable automatic `toString()` or automatic property/getter evaluation if the IDE supports it.
- Do not expand lazy associations when only scalar fields are needed.
- Use watch expressions reading only IDs or fields already known to be loaded.
- Do not call `getEmployees().size()` in Evaluate just "to peek."
- When data inspection is needed, write a narrowly scoped debug query/DTO inside the transaction.
- Use SQL logs to spot queries emitted during inspection.

Exact setting names vary across IntelliJ IDEA, Eclipse, VS Code, and debugger plugins. The principle is controlling **automatic property evaluation** and avoiding unintentional expansion of lazy object graphs.

## 8. Java Serialization: Entities Are Not a Wire Format

Java serialization uses object graph traversal to write object state to a stream. If an entity references a collection, the collection references children, and children reference the parent back, the serializer can walk the entire graph.

```java
try (ObjectOutputStream out =
        new ObjectOutputStream(outputStream)) {
    out.writeObject(department);
}
```

Behavior depends on whether entities/associations implement `Serializable`, Hibernate proxy/persistent collection versions, whether collections are initialized, whether the Session is open or closed, and custom serialization hooks.

### Detached Proxies and Lazy Collections

```java
Department department;

try (Session session = sessionFactory.openSession()) {
    department = session.find(Department.class, 10L);
    // Do not access employees.
}

// Session is closed.
serialize(department);
```

If serialization tries to read an uninitialized collection, Hibernate cannot run a SELECT on its own using the closed Session. Depending on proxies/collections and serialization mechanics, the operation may throw `LazyInitializationException` or another exception, serialize a proxy/initializer representation lacking association data, or fail due to a non-serializable component. Behavior can differ across versions.

**Do not rely on internal proxy serialization to exchange data between services/processes.** Java serialization of Hibernate entities is not a stable API contract.

### Why Not Simply Keep the Session Open During Serialization?

Keeping the Session open might allow serialization to succeed by lazy-loading the entire graph, yet can generate N+1, load unneeded data, hold transactions/connections longer, and expose internal fields. A better solution is mapping entities to DTOs inside a transaction with a clear fetch plan.

## 9. JSON Serialization and Jackson: Getters Are Entry Points to Lazy Loading

Jackson typically introspects bean properties and calls getters to produce JSON. If a getter returns a lazy proxy/collection, the serializer can traverse further into that object.

Controller example:

```java
@GetMapping("/departments/{id}")
public Department getDepartment(@PathVariable Long id) {
    return departmentRepository.findById(id).orElseThrow();
}
```

When Spring/Jackson serializes the result, the graph can be traversed:

```text
Department
  -> employees
      -> Employee
          -> department
              -> employees
                  -> ...
```

Risks include lazy loading during serialization, N+1, JSON cycles, LazyInitializationException, and returning excessive data outside the API contract.

### 9.1. @JsonIgnore

```java
@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
@JsonIgnore
private List<Employee> employees = new ArrayList<>();
```

`@JsonIgnore` instructs Jackson to skip this property. Yet it does not change Hibernate's fetch strategy, does not turn the entity into a DTO, and does not affect debuggers/loggers/other serializers. If the API needs employees, define an appropriate response model.

### 9.2. @JsonManagedReference and @JsonBackReference

```java
public class Department {
    @JsonManagedReference
    private List<Employee> employees;
}

public class Employee {
    @JsonBackReference
    private Department department;
}
```

These annotations can prevent serialization loops under suitable configuration. However, **preventing loops does not mean preventing lazy loading**: Jackson can still traverse `employees` and load the collection.

### 9.3. @JsonIdentityInfo

Jackson can use object identity to represent repeated references rather than serializing the same object infinitely. This partially addresses cycle representation, yet does not itself guarantee Hibernate associations will not be initialized.

**Solving JSON circular references and controlling fetch plans are two separate concerns.**

## 10. Hibernate Module for Jackson Does Not Replace DTOs

Jackson has versioned Hibernate integration modules (for instance, a module for Hibernate 6). The module understands proxies/persistent collections and offers options to serialize uninitialized proxies accordingly.

Some options can affect:

- Whether to force-load lazy properties during serialization.
- Whether to serialize identifiers of uninitialized proxies.
- How persistent collections and Hibernate proxies are handled.
- How detached entities are handled.

Class/package names and options vary across Jackson Hibernate module versions; choose the module matching your Hibernate major version.

### Be Careful with FORCE_LAZY_LOADING

If configured to force loading lazy properties during serialization, the serializer can emit SQL and load the graph. This turns response rendering into a source of implicit queries.

Do not enable force lazy loading just to avoid detached proxy errors without measuring query counts and data scope.

### Serializing Identifiers Instead of Loading Proxies

Some module configurations can represent an uninitialized proxy by its identifier. This helps in certain responses, yet the JSON structure can differ from an initialized entity; does not guarantee all associations are represented uniformly; does not replace DTOs; and does not address sensitive fields.

## 11. DTOs Are a Safe Boundary Between Entities and APIs

A reliable way to stop serializers from walking entity graphs is **never returning Hibernate entities directly outside services/controllers**.

Entity:

```java
@Entity
public class Department {
    @Id
    private Long id;
    private String code;
    private String name;

    @OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
    private List<Employee> employees = new ArrayList<>();
}
```

DTO:

```java
public record DepartmentResponse(
    Long id,
    String code,
    String name,
    List<EmployeeSummary> employees
) {}

public record EmployeeSummary(
    Long id,
    String fullName
) {}
```

Mapping inside the transaction:

```java
@Transactional(readOnly = true)
public DepartmentResponse getDepartment(long id) {
    Department department = repository.findById(id)
        .orElseThrow(DepartmentNotFoundException::new);

    List<EmployeeSummary> employees =
        department.getEmployees().stream()
            .map(e -> new EmployeeSummary(
                e.getId(),
                e.getFullName()
            ))
            .toList();

    return new DepartmentResponse(
        department.getId(),
        department.getCode(),
        department.getName(),
        employees
    );
}
```

The example intentionally accesses the collection inside the transaction. The fetch plan must match the number of Departments/Employees; if only one Department, JOIN fetch or entity graph may be reasonable. If many Departments, BATCH/SUBSELECT or DTO projection may be better.

When the method returns, the response holds only scalars and plain Java DTOs. Jackson no longer has to walk through Hibernate proxies to build JSON.

### DTOs Do Not Automatically Make Queries Fast

If a mapper invokes getters on a LAZY collection across 100 entities, it can still produce N+1 before the DTO is constructed. DTOs protect the **serialization boundary**, yet still need the right fetch plan in the data-reading layer.

## 12. Direct DTO Projections from Queries

If an API only needs a few fields, you can avoid hydrating an entity graph:

```java
public record DepartmentRow(
    Long id,
    String code,
    String name
) {}
```

```java
List<DepartmentRow> rows = entityManager.createQuery(
    "select new com.example.api.DepartmentRow(" +
    " d.id, d.code, d.name" +
    ") from Department d " +
    "where d.active = true",
    DepartmentRow.class
).getResultList();
```

The projection returns only needed data and carries no lazy entity collections outward. If employee summaries are needed, you can write a separate query fetching employee rows for the set of department IDs, a DTO query with join/aggregate, or batch by ID.

## 13. Explicit Fetch Plans: Load Only What the API Truly Needs

### 13.1. JOIN FETCH for One Owner

```java
Department department = entityManager.createQuery(
    "select distinct d " +
    "from Department d " +
    "left join fetch d.employees " +
    "where d.id = :id",
    Department.class
)
.setParameter("id", id)
.getSingleResult();
```

Fits when one Department and its collection need to be loaded together. Watch child counts and other collections.

### 13.2. EntityGraph

```java
EntityGraph<Department> graph =
    entityManager.createEntityGraph(Department.class);
graph.addAttributeNodes("employees");

Department department = entityManager.find(
    Department.class,
    id,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

EntityGraph expresses associations to fetch per use case. The provider decides the SQL shape; do not assume EntityGraph is always equivalent to JOIN FETCH.

### 13.3. Batch/Subselect for Multiple Owners

If a page needs collections for many owners, consider `@BatchSize` or `@Fetch(FetchMode.SUBSELECT)` when the owner group size and proportion of used collections fit. If only a subset of fields is needed, DTO projections are usually clearer.

### 13.4. Do Not Use EAGER to Fix Serialization Errors

Changing a collection to EAGER can load larger graphs in many use cases, increasing queries and memory. Choose fetch plans at the query/service boundary; do not turn every association eager just so Jackson avoids lazy proxies.

## 14. Do Not Use OSIV as a Way to Make Serialization Safe

Open Session in View (OSIV) can keep the Session open throughout a web request. That allows lazy getters during Jackson serialization to query the database.

Yet OSIV does not make serialization free:

- SQL can be emitted during response rendering.
- N+1 becomes harder to detect because it sits outside service methods.
- The business transaction may have ended while the Session remains open.
- Response latency depends on queries emitted during serialization.
- Data can be read at a different point in time from earlier business steps.

OSIV is an architectural choice with trade-offs, not a solution for returning entities directly. DTOs and explicit fetch plans give better API control.

## 15. Serialization Can Expose Data That Should Not Be Public

Entities often hold persistence-oriented fields:

```java
@Entity
public class UserAccount {
    @Id
    private Long id;
    private String email;
    private String passwordHash;
    private String resetToken;

    @OneToMany(fetch = FetchType.LAZY, mappedBy = "user")
    private List<LoginSession> loginSessions;
}
```

Returning this entity directly from a controller risks serializing `passwordHash`, `resetToken`, `loginSessions`, or audit fields outside the caller's permissions.

`@JsonIgnore` can reduce risk on one property, yet an allow-list DTO is safer because the response contains only fields designed to be exposed.

**Do not use entities as API contracts just because Jackson can serialize them.** Database schemas and response schemas have different lifecycles, access rights, and compatibility requirements.

## 16. equals() and hashCode() Can Also Load the Graph

It is not only `toString()` that is dangerous:

```java
@Override
public boolean equals(Object other) {
    if (this == other) {
        return true;
    }
    if (!(other instanceof Department that)) {
        return false;
    }
    return Objects.equals(employees, that.employees);
}
```

Comparing two collections can initialize lazy collections, compare each Employee, access Department back, and cause recursion or extra queries.

`hashCode()` is also risky if it uses associations/collections. When an entity is a key in a HashMap/HashSet, a seemingly pure Java operation can trigger lazy loading.

Principles:

- Avoid associations and collections in `equals`/`hashCode`.
- Choose an identity strategy matching the entity lifecycle.
- Be careful with generated IDs absent in transient state.
- Be careful with proxy subclasses and class comparison.
- Do not let mutable fields participate in hash codes while the entity sits in a hash collection.
- Test equality across proxy, managed, detached, and transient entities.

There is no single simple `equals`/`hashCode` snippet correct for every entity. Many applications use an immutable business key with true uniqueness, or an ID strategy that explicitly handles transient state.

## 17. Other Tools Can Also Introspect Entities

Beyond Jackson and debuggers, these libraries can call getters or traverse fields:

- Bean introspection and expression languages.
- Template engines rendering objects.
- Mapping frameworks such as ModelMapper or bean copiers.
- Validation frameworks reading properties.
- Other JSON/XML serializers.
- Snapshot/testing assertion libraries.
- Audit/change tracking utilities.
- IDE-generated watches or auto-displays.

Look for warning signs: a library accepts an entity instead of a DTO; automatically discovers properties; invokes getters/iterators/`toString`; getters can trigger lazy loads; SQL fires during the library call rather than the main query.

If a mapper auto-copies all fields, restrict mapping via allow-lists or map manually to DTOs. Do not let libraries explore the whole entity graph by default.

## 18. How to Check Whether an Operation Initialized Lazy State

Hibernate provides a helper:

```java
import org.hibernate.Hibernate;

boolean initialized =
    Hibernate.isInitialized(department.getEmployees());
```

`Hibernate.isInitialized(...)` indicates whether a proxy/collection is initialized. It is useful in tests and diagnostics. However, the expression `department.getEmployees()` still invokes the getter; with certain mappings/bytecode enhancement, pay attention to how references are obtained. This helper does not replace SQL monitoring.

Jakarta Persistence also has:

```java
boolean loaded = entityManagerFactory
    .getPersistenceUnitUtil()
    .isLoaded(department, "employees");
```

`PersistenceUnitUtil.isLoaded(entity, attributeName)` is the API for checking loaded state per the JPA contract. Do not use `getEmployees().size()` to "check whether loaded," since that operation itself can initialize the collection.

### SQL Logs

In a Spring Boot app with Hibernate 6:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Enable temporarily in test environments. Bind parameter logs can contain sensitive data.

### Hibernate Statistics

Statistics can be enabled:

```properties
hibernate.generate_statistics=true
```

Then use `SessionFactory.getStatistics()` to view entity/collection fetch counts and query executions depending on version. Statistics have their own scope and overhead; in tests, reset or isolate counts between scenarios.

### StatementInspector

Hibernate provides `org.hibernate.resource.jdbc.spi.StatementInspector` to observe SQL statements before they hit JDBC. This is a helpful hook in integration tests, though counting SQL alone is insufficient to tell whether a statement came from the serializer or the service. Combine with correlation IDs, thread context, and execution timing.

## 19. Testing: Serialization Must Not Emit Unexpected SQL

A useful test separates three phases:

1. Load entities per the defined fetch plan.
2. Snapshot SQL count or collection state.
3. Serialize DTO/response and assert no unexpected queries were emitted.

Conceptual example:

```java
DepartmentResponse response =
    departmentService.getDepartment(id);

long beforeSerialization =
    sessionFactory.getStatistics().getPrepareStatementCount();

objectMapper.writeValueAsString(response);

long afterSerialization =
    sessionFactory.getStatistics().getPrepareStatementCount();

assertEquals(beforeSerialization, afterSerialization);
```

This example needs adjustment for the test environment: Statistics is a SessionFactory-level counter and can suffer interference if tests run in parallel; reset/isolate it and execute no other queries between the two checkpoints.

If a project has a reason to serialize an entity, write a dedicated test with the exact production ObjectMapper/modules:

- Ensure uninitialized lazy associations exist.
- Record SQL count before serialization.
- Serialize and inspect emitted SQL.
- Verify JSON contains no sensitive fields.
- Test bidirectional associations to catch recursion.
- Test detached entities to observe behavior when the Session is closed.

### Checking Debuggers

Debuggers are harder to automate. In development, disable automatic `toString`/getter evaluation, compare SQL without inspection versus expanding collection nodes, avoid watch expressions with side effects, and use dedicated debug DTOs/queries when inspecting associations.

## 20. Safe Service Implementation Pattern

A read service can:

1. Choose a fetch plan.
2. Load entities/associations inside the transaction.
3. Convert to a DTO with allow-listed fields.
4. Return the DTO to the controller.
5. Let Jackson serialize plain Java DTOs.

Example:

```java
@Service
public class DepartmentQueryService {

    private final EntityManager entityManager;

    public DepartmentQueryService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional(readOnly = true)
    public DepartmentResponse getDepartment(long id) {
        Department department = entityManager.createQuery(
            "select distinct d " +
            "from Department d " +
            "left join fetch d.employees " +
            "where d.id = :id",
            Department.class
        )
        .setParameter("id", id)
        .getSingleResult();

        List<EmployeeSummary> employees =
            department.getEmployees().stream()
                .map(employee -> new EmployeeSummary(
                    employee.getId(),
                    employee.getFullName()
                ))
                .toList();

        return new DepartmentResponse(
            department.getId(),
            department.getCode(),
            department.getName(),
            employees
        );
    }
}
```

This example fits one Department and a collection needed immediately. If the collection can be very large, do not join fetch all of it; paginate Employees in a separate query and return an appropriate DTO.

Controller:

```java
@RestController
@RequestMapping("/departments")
public class DepartmentController {

    private final DepartmentQueryService queryService;

    public DepartmentController(DepartmentQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping("/{id}")
    public DepartmentResponse get(@PathVariable long id) {
        return queryService.getDepartment(id);
    }
}
```

The controller receives no Hibernate entities; the response model was already created in the service. The serializer does not need to call getters on proxies or collection wrappers.

## 21. Be Careful with Logging in Exception Handlers

When catching errors, many applications log:

```java
log.error("Failed to process department: {}", department, ex);
```

If the log level is enabled and `toString()` traverses associations, error handling can generate more SQL right after the main error. If the transaction rolled back or the Session closed, the logger can even cause a secondary LazyInitializationException/exception.

Instead, log:

```java
log.error(
    "Failed to process departmentId={}, requestId={}",
    departmentId,
    requestId,
    ex
);
```

Keep logging the exception and correlation IDs; there is no need to serialize entity graphs for investigation.

## 22. Avoid Putting Entities into Message Queues or Distributed Caches

Java serialization of an entity can tie into Hibernate proxies/initializers, persistent collection wrappers, lazy attribute interceptors, entity classes/versions, and large association graphs.

Putting that object into a message broker or distributed cache couples producers/consumers to ORM details, classpaths, and versions. Consumers lack the producer's Session to lazy-load.

Instead, define a message contract:

```java
public record DepartmentChangedEvent(
    Long departmentId,
    String departmentCode,
    String eventId,
    Instant occurredAt
) {}
```

Messages should contain identifiers and data required by the event contract. If a consumer needs more information, it loads via its own service/database with proper version/idempotency handling.

## 23. Common Misconceptions

### "LAZY means the serializer will skip the association"

No. Serializers can invoke getters and initialize lazy associations.

### "Jackson only reads fields so it will not call Hibernate"

Do not assume that. Jackson has multiple ways to introspect; getter/field visibility and modules/configuration dictate behavior. Even if reading fields directly, do not treat it as a safety guarantee for entity graphs.

### "@JsonIgnore fixes N+1"

It can exclude one property from JSON, yet does not fix the overall fetch plan, logging/debuggers, or other access paths.

### "@JsonManagedReference solves lazy loading"

No. It helps manage circular references in JSON, not prevent associations from being accessed.

### "Parameterized logging cannot trigger lazy loading"

No. It avoids formatting when the level is off, yet when enabled it can call `toString`; argument expressions also always evaluate upfront.

### "The debugger only displays data already present"

No. The IDE can call getters/`toString` or iterate collections when rendering objects.

### "Lombok @Data is safe for every entity"

No. Auto-generated methods can traverse every field, including lazy associations and bidirectional relationships.

### "Keeping the Session open is the best solution"

No. It can turn serialization into a source of uncontrolled queries, increase N+1, and hold resources longer.

### "DTOs automatically eliminate N+1"

No. Mappers can invoke lazy collections and emit N+1 before creating DTOs. DTOs need an accompanying fetch plan.

### "If an object is serializable, it can serve as an API"

No. Serializable does not mean the schema is stable, safe, or suitable for exposure.

## 24. Investigation Process When Logs/Serialization Load the Whole Graph

When SQL fires during logging, debugging, or serialization:

1. **Identify the trigger.** Logger calling `toString()`, Jackson calling getters, debugger evaluating properties, or mapper traversing graph?
2. **Identify the lazy association.** Which to-one proxy, persistent collection, or lazy basic attribute was initialized?
3. **Read SQL logs.** One query or an N+1 sequence? Did queries fire in service, serialization, or exception handling?
4. **Check relationship cycles.** Is there bidirectional parent-child causing `toString`/serializer recursion?
5. **Check auto-generated code.** Do Lombok `@Data`, `@ToString`, or `@EqualsAndHashCode` include associations?
6. **Check Session scope.** Was the collection accessed while the Session was open or after detach/close?
7. **Choose response/log shape.** Are allow-listed DTOs or scalar IDs sufficient?
8. **Choose fetch plan.** JOIN, EntityGraph, BATCH, SUBSELECT, or projection per use case?
9. **Re-measure query count and data.** Do not verify only that exceptions disappeared.
10. **Add regression tests.** Serializing/logging responses must emit no unexpected SQL and expose no sensitive data.

## 25. Hands-On Exercise: Finding a Log Line That Causes N+1

Create a Department with many Employees, mapping `employees` as LAZY.

### Part A — Dangerous toString

1. Write `Department.toString()` printing `employees` as well.
2. Load 20 Departments in one Session.
3. Call `log.debug("Departments: {}", departments)` with DEBUG enabled.
4. Observe SQL and how many collections initialize.
5. Disable DEBUG and compare with `log.debug("Departments: " + departments)`.

Goal: distinguish parameterized logging from string concatenation and recognize that `toString()` can traverse the graph.

### Part B — Debugger

1. Set a breakpoint after querying Departments.
2. Observe SQL before inspecting.
3. Expand `employees` in Variables.
4. Observe emitted SQL.
5. Disable automatic `toString`/property evaluation and repeat.

### Part C — Jackson

1. Return the Department entity directly from a test controller.
2. Use the production ObjectMapper to serialize.
3. Check SQL, recursion, and LazyInitializationException.
4. Add a DTO response and map inside the transaction.
5. Confirm serializing the DTO emits no additional SQL.

### Part D — Lombok

1. Add `@Data` to a bidirectional entity.
2. Call `toString()`, `equals()`, and `hashCode()`.
3. Observe lazy initialization/recursion.
4. Switch to explicit inclusion and an appropriate equality strategy.

### Part E — Detached Entity

1. Load Department without initializing `employees`.
2. Close the Session.
3. Attempt to serialize.
4. Note behavior per the active Hibernate/Jackson module.
5. Switch to a DTO created inside the transaction and compare.

## 26. Safe Design Checklist

| Location | Do | Avoid |
|---|---|---|
| Entity `toString()` | ID and small, non-sensitive scalar fields | Collections/to-one associations |
| Lombok | Selective getters/setters, explicit include/exclude | Default `@Data` on entity graphs |
| equals/hashCode | Clear identity strategy without traversing associations | Comparing collections or entity graphs |
| Logging | ID, business key, correlation ID, existing scalars | Passing entity graphs or calling lazy getters in arguments |
| Debugger | Inspect scalars/IDs, disable auto evaluation if needed | Expanding all lazy associations |
| Java serialization | Use DTOs/message contracts | Using Hibernate entities/proxies as wire format |
| Jackson | Serialize allow-list DTOs | Returning entity graphs directly |
| Fetch plan | Query/EntityGraph/BATCH/SUBSELECT per use case | Converting every association to EAGER |
| Session | Map DTOs while context is valid | Relying on lazy loading after Session close |
| Testing | Count SQL, check initialized state and response fields | Checking only that JSON "returned something" |

## 27. Principles to Remember

1. **Hibernate proxies and persistent collections are objects with behavior**, capable of loading data when getters/iterators/size or corresponding operations are called.
2. **Bytecode enhancement does not eliminate lazy-loading risks from observation.** Field accesses can be intercepted and trigger attribute loading.
3. **Do not include associations in an entity's `toString()`.** Bidirectional graphs can cause both N+1 and infinite recursion.
4. **Avoid default `@Data` on entities.** Control `toString`, `equals`, and `hashCode` separately; explicitly exclude associations.
5. **Parameterized logging only defers formatting**, not argument expressions; when DEBUG is enabled, loggers can still call `toString`.
6. **Debuggers can automatically call getters/`toString` or iterate collections.** Control auto evaluation and use scalar watch expressions.
7. **Java serialization and JSON serialization are not fetch strategies.** They can traverse object graphs and initialize lazy state.
8. **`@JsonIgnore`/back-references handle JSON representation**, not replace fetch plans or protect all access paths.
9. **Allow-list DTOs are a clear API boundary**, yet must be mapped with a suitable fetch plan to avoid N+1 inside the service.
10. **Verify with SQL logs, statistics, and integration tests.** Safe logging/serialization must emit no unexpected queries and expose no data leaks.

When an operation meant purely to inspect an object causes Hibernate to load excessive data, trace the chain **observation tool → getter/`toString`/property traversal → proxy/collection initialization → SQL**. Lean entity design, clear DTOs, and intentional fetch plans keep logs, debuggers, and serialization from turning into hidden database queries.

### Official References

- [Hibernate ORM User Guide — Bytecode enhancement](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#BytecodeEnhancement)
- [Hibernate ORM User Guide — Fetching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#fetching)
- [Hibernate ORM Javadocs — Hibernate utility class](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/Hibernate.html)
- [Hibernate ORM Javadocs — PersistentCollection](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/collection/spi/PersistentCollection.html)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
- [Jackson Datatype Hibernate modules](https://github.com/FasterXML/jackson-datatype-hibernate)
- [Lombok — @ToString](https://projectlombok.org/features/ToString)
- [Lombok — @EqualsAndHashCode](https://projectlombok.org/features/EqualsAndHashCode)
- [SLF4J Manual — Parameterized logging](https://www.slf4j.org/manual.html)
