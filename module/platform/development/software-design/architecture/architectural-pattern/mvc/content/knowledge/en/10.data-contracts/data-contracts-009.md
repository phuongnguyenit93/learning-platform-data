# Keeping UI Contracts Stable When the Storage Model Changes

## 1. The Problem to Solve

In an MVC application, data crosses multiple boundaries: the database, the Domain Model, application services, the Controller, and the View or API client. These layers serve different purposes, so they do not need to share a single object structure.

Storage models frequently change with operational and development needs. One table may be split into multiple tables; column names may be normalized; data may migrate from a relational database to another service; or a field may become computed rather than stored directly. Those changes should not automatically force HTML UIs or API clients to change alongside them.

For example, initially a `customer` table stores a single `full_name` column. Later the system splits it into `first_name` and `last_name`, or moves profile details into a `customer_profile` table. If the Controller returns the table-mapped entity directly, storage changes alter the JSON or properties the View relies upon. Clients are disrupted even though the business meaning of "the customer's display name" did not change.

The solution is to define **dedicated interface contracts** for inbound and outbound data, and map between those contracts, the Domain Model, and the storage model. The Controller and View depend on purposefully designed contracts; database details stay behind repositories and adapters.

## 2. Distinguishing Data Models

The word *Model* is often applied to many kinds of objects. Distinguishing their roles prevents accidentally coupling the UI to the database schema.

| Model Type | Purpose | Example |
|---|---|---|
| Persistence Model / Entity | Maps stored data and database relationships | `CustomerEntity` with `firstName`, `lastName`, `profileId` |
| Domain Model | Expresses business concepts, state, and rules | `Customer` with rename behavior and status checks |
| Request DTO / Form Object | Describes data clients are allowed to submit | `UpdateCustomerRequest` |
| Response DTO | Describes data the API commits to return | `CustomerResponse` |
| View Model / Page Model | Describes data and state needed by a screen | `CustomerDetailPage` |
| Framework Model | Attribute container the Controller passes to templates | `org.springframework.ui.Model` |

These models may share overlapping fields, yet they should not be conflated by default. Entities serve storage; Domain Models protect business logic; DTOs and View Models define boundary communication contracts.

Specifically, Spring MVC's `org.springframework.ui.Model` is merely a place to attach attributes for the View. It is neither a Domain Model nor an ORM entity.

## 3. Why Should Entities Not Be Returned Directly to the UI?

Returning a JPA entity or persistence object directly to a View or API seems convenient because it reduces mapping classes. However, this approach creates an implicit contract tied to storage details.

Common risks include:

- **Schema leakage:** renaming columns or entity relationships can alter JSON structures or template properties.
- **Unintended data exposure:** entities may hold internal emails, admin flags, payment details, or server-only fields.
- **ORM relationships dragged along:** serializing lazy relationships can trigger unintended queries, circular references, or errors after the persistence session closes.
- **Poor change control:** adding a field to an entity can accidentally expose that field in responses.
- **Tightly coupled lifecycles:** the database must change around client needs, or clients must update on every database refactor.
- **Awkward UI representation:** entities can contain complex structures whereas screens only need a few formatted fields.

Not every application needs a DTO class per table. At public boundaries or boundaries with independent change lifecycles, however, explicit contracts reduce coupling and tighten data control.

## 4. How Does a Stable Interface Contract Work?

A typical read flow in Web MVC:

```mermaid
flowchart TD
    A[Database schema] --> B[Repository / Persistence Adapter]
    B --> C[Persistence Model or Query Model]
    C --> D[Mapper / Application Service]
    D --> E[Response DTO or View Model]
    E --> F[Controller]
    F --> G[JSON response or View]
    G --> H[API client / Browser]
```

Each boundary has a distinct duty:

1. The Repository reads and writes data under the current schema.
2. The Persistence Model describes how data is stored or queried.
3. The Mapper or application layer translates data into a model suited to the use case.
4. The Response DTO or View Model expresses the contract the UI needs.
5. The Controller returns that contract as JSON or supplies it to a View.

When the schema changes, repositories and mappings can be adjusted while the UI contract stays unchanged. If the underlying business meaning genuinely changes, the contract can evolve deliberately under a compatibility policy.

## 5. Example: Changing the Customer Table Structure While Keeping the API

Suppose the current API returns:

```json
{
  "id": "7e5d3b3d-4c8a-4a63-b89b-4d5b3b2e1001",
  "displayName": "Nguyen An",
  "email": "an@example.test",
  "active": true
}
```

This is the contract clients rely on. Clients need to know that a customer has `displayName`, `email`, and `active` status; clients do not need to know whether the name is stored in one column or combined from two columns.

### 5.1. Initial Persistence Model

In the first version, the entity maps a single `full_name` column:

```java
@Entity
@Table(name = "customer")
public class CustomerEntity {
    @Id
    private UUID id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @Column(name = "email_address", nullable = false)
    private String emailAddress;

    @Column(name = "active", nullable = false)
    private boolean active;

    protected CustomerEntity() {
        // Default constructor for JPA
    }

    public CustomerEntity(UUID id, String fullName,
                          String emailAddress, boolean active) {
        this.id = id;
        this.fullName = fullName;
        this.emailAddress = emailAddress;
        this.active = active;
    }

    // Getters and setters
}
```

### 5.2. Response DTO Contract

The Response DTO is defined in the language of the API:

```java
public record CustomerResponse(
        UUID id,
        String displayName,
        String email,
        boolean active) {
}
```

The Mapper transforms the entity into the DTO:

```java
public class CustomerResponseMapper {
    public CustomerResponse toResponse(CustomerEntity entity) {
        return new CustomerResponse(
                entity.getId(),
                entity.getFullName(),
                entity.getEmailAddress(),
                entity.isActive());
    }
}
```

The Controller returns the DTO:

```java
@RestController
@RequestMapping("/api/customers")
public class CustomerController {
    private final CustomerRepository repository;
    private final CustomerResponseMapper mapper;

    public CustomerController(
            CustomerRepository repository,
            CustomerResponseMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @GetMapping("/{id}")
    public CustomerResponse detail(@PathVariable UUID id) {
        CustomerEntity customer = repository.findById(id)
                .orElseThrow(() -> new CustomerNotFoundException(id));
        return mapper.toResponse(customer);
    }
}
```

This example is abridged to illustrate mapping; in larger applications, the Controller typically calls a query service or Application Service instead of using the repository directly.

### 5.3. Persistence Model After Schema Change

Later, the database splits `full_name` into two columns:

```java
@Entity
@Table(name = "customer")
public class CustomerEntity {
    @Id
    private UUID id;

    @Column(name = "first_name", nullable = false)
    private String firstName;

    @Column(name = "last_name", nullable = false)
    private String lastName;

    @Column(name = "email_address", nullable = false)
    private String emailAddress;

    @Column(name = "active", nullable = false)
    private boolean active;

    protected CustomerEntity() {
        // Default constructor for JPA
    }

    public CustomerEntity(UUID id, String firstName, String lastName,
                          String emailAddress, boolean active) {
        this.id = id;
        this.firstName = firstName;
        this.lastName = lastName;
        this.emailAddress = emailAddress;
        this.active = active;
    }

    // Getters and setters
}
```

Only the mapper needs to know how to assemble the display name from the two fields:

```java
public class CustomerResponseMapper {
    public CustomerResponse toResponse(CustomerEntity entity) {
        String displayName = (entity.getFirstName() + " "
                + entity.getLastName()).trim();

        return new CustomerResponse(
                entity.getId(),
                displayName,
                entity.getEmailAddress(),
                entity.isActive());
    }
}
```

`CustomerResponse` keeps the exact same structure. Clients continue reading `displayName` without needing to know the new schema has two columns. This is the benefit of defining the contract at the interface boundary rather than letting the entity dictate JSON.

## 6. Separating Input and Output Data Contracts

Requests and responses usually serve different purposes, so they should be designed separately.

Example customer update form:

```java
public record UpdateCustomerRequest(
        @NotBlank @Size(max = 80) String firstName,
        @NotBlank @Size(max = 80) String lastName,
        @Email @Size(max = 254) String email) {
}
```

The request allows clients to submit only updatable fields. Fields such as `id`, `createdAt`, `role`, `active`, `approvedBy`, or `version` can be server-managed and must not be automatically bound from the body if the use case forbids it.

Responses can include derived data absent from requests:

```java
public record CustomerDetailResponse(
        UUID id,
        String displayName,
        String email,
        boolean active,
        Instant createdAt,
        String accountStatusLabel) {
}
```

Do not use a single DTO for every operation merely because the fields look similar. Create, update, list, and detail operations can each require different contracts. However, avoid over-splitting DTOs if two use cases genuinely share the exact same requirements and lifecycle.

## 7. Contracts for HTML Views and APIs Can Differ

An HTML screen and an API response may be backed by the same Domain Model yet need different presentation data.

For example, a customer detail page might need:

```java
public record CustomerDetailPage(
        String displayName,
        String formattedCreatedAt,
        String statusLabel,
        boolean canEdit,
        List<OrderSummaryItem> recentOrders) {
}
```

The API can return `createdAt` in standard ISO 8601 time and status as a stable code; the View Model can carry `formattedCreatedAt` and a localized `statusLabel`. Do not force an API to return date strings formatted for one browser's locale.

Key principles:

- API Response DTOs should represent data in a machine-processable, stable contract.
- View Models may contain labels, display states, navigation URLs, and UI flags.
- Do not place real authorization logic in a View Model. `canEdit` only toggles UI controls; endpoints must still check permissions on the server.
- Never let templates depend on entities or ORM relationships.

## 8. Rules for Designing Stable Contracts

A stable contract does not mean one that never changes. It means changes are managed and intentional.

### 8.1. Preserve Field Names and Meanings

If clients rely on `displayName`, do not rename it to `name` just because the database renamed columns to `first_name` and `last_name`. Interface field names should reflect the contract language, not mirror column names.

### 8.2. Add Fields Compatibly

Adding optional fields is usually less disruptive than deleting or changing field types. Still, some clients enforce strict schemas or deserialize into types that reject unknown fields. Check actual client behavior and document compatibility policies.

When adding a field:

- Specify whether the value may be absent or is always present.
- Specify the meaning when `null`, omitted, or holding a default value.
- Never alter the meaning of existing fields.
- Update documentation and contract tests.

### 8.3. Do Not Silently Change Types or Units

Do not change `price` from decimal to string or from VND to thousands of VND without changing the contract. Do not change a UTC timestamp to a time-zone-less local time string. When changes are needed, introduce new fields or versions with a client migration plan.

### 8.4. Design Extensible Enums

Clients may encounter new enum values as business logic adds states. Clients should have a default branch for unknown values, or the API must document how enums evolve. Do not assume an enum set is forever fixed if the contract permits new statuses.

### 8.5. Pagination and Filtering Are Part of the Contract

Do not let database pagination mechanics dictate the UI directly. The contract can expose `items`, `page`, `size`, `totalElements`, or cursors. Switching from offset pagination to cursor pagination requires assessing client impact and potentially introducing a new endpoint or version.

## 9. Changing Database Schemas Without Breaking the Application

When schemas change, the **expand-and-contract** strategy enables safe rollouts, especially when multiple application versions run concurrently during deployments.

Example migrating from `full_name` to `first_name` and `last_name`:

1. **Expand:** add the two new columns, initially nullable or with suitable defaults; keep the old column intact.
2. **Backfill:** populate the new columns from existing data via a controllable, verifiable migration.
3. **Dual compatibility:** deploy code that reads the new structure and, if required, continues writing compatibly during the transition window.
4. **Switch:** route primary queries to the new columns once data is ready.
5. **Verify:** monitor record counts, missing data, write errors, and read outputs during transition.
6. **Contract:** drop `full_name` only after every application instance, job, report, and consumer no longer depends on it.

```mermaid
flowchart LR
    A[Old schema] --> B[Expand: add new columns]
    B --> C[Backfill data]
    C --> D[Code compatible with old and new]
    D --> E[Switch reads/writes to new schema]
    E --> F[Verify consumers]
    F --> G[Contract: drop old column]
```

Specific strategies depend on the database, data scale, and deployment model. Dual-writes are not always necessary; if used, define write ordering, partial-failure handling, and reconciliation checks. For large datasets, run backfills in resumable, idempotent batches.

The key point is that schema migrations and API/View contract changes are independent kinds of changes. Schemas can evolve without changing responses; responses can also evolve while schemas remain unchanged.

## 10. Mapping and Its Placement in MVC

Mapping can live in different places depending on complexity:

- Pure mappers for simple DTOs can live in the application layer or a dedicated mapping package.
- Query services can project data directly into read DTOs when only reading and loading full aggregates is unnecessary.
- Domain Models should not hold JSON annotations or know API field names if doing so couples them to the protocol.
- Controllers can perform tiny mappings, yet should not hold complex or duplicated transformation logic across endpoints.
- Repositories should not return public JSON structures to avoid defining contracts, unless it is an explicitly designed read model at a query boundary.

A good mapper is clear and testable. Do not introduce heavy mapping frameworks for a few simple fields; equally, do not repeat identical conversions across multiple Controllers.

## 11. Error Contracts and Optional Data

Contracts cover more than success responses. Clients also need to know how to interpret errors, missing data, and nullable fields.

Example of a stable error response:

```json
{
  "type": "https://api.example.test/problems/customer-not-found",
  "title": "Customer not found",
  "status": 404,
  "code": "CUSTOMER_NOT_FOUND",
  "detail": "The requested customer could not be found."
}
```

The `code` lets clients handle errors programmatically; `title` and `detail` are for humans. Never force clients to parse message prose to guess the error cause.

For optional fields, define clearly:

- Does an omitted field mean not provided, not loaded, or not applicable?
- Does `null` mean no value, hidden, or unknown?
- Does an empty string differ from `null`?
- On partial updates, does omitting a field keep it unchanged or clear its value?

Specifically for `PATCH`, the semantics of omitted fields and fields sent as `null` depend on the chosen patch format. Document them clearly in the contract.

## 12. Versioning When Contract Changes Are Genuinely Needed

If a breaking change is necessary, use versioning instead of silently breaking clients.

Common strategies:

- URL versioning, such as `/api/v1/customers` and `/api/v2/customers`.
- Media type or header versioning per API policy.
- Maintaining the old endpoint during a transition period before sunsetting on a published schedule.

Do not bump API versions merely because the database schema changed. Versioning is for external contract changes. When introducing a new version, specify:

1. Differences between the old and new versions.
2. Support window for the old version.
3. How clients discover and migrate to the new version.
4. Compatibility tests for both versions during transition.
5. Sunset date and consumer notification plan.

## 13. Testing Data Contracts

Contract tests ensure internal changes do not accidentally alter responses that clients depend on.

| Test Type | Goal | Example |
|---|---|---|
| Mapper unit test | Mapping from persistence/domain model to DTO is accurate | `firstName` + `lastName` produces `displayName` |
| Controller test | Endpoint returns right status, content type, and fields | JSON still contains `displayName`, `email`, `active` |
| Serialization test | Data types and JSON formats remain stable | UUID, timestamp, decimal, and nullability |
| Consumer contract test | Provider satisfies registered client expectations | Client expects `displayName` and error code `CUSTOMER_NOT_FOUND` |
| Schema migration test | Old data migrates accurately to new schema | Backfill names and check missing records |
| Compatibility test | New version still serves old consumers during support window | Response adds field without changing existing fields |

Example mapper test:

```java
class CustomerResponseMapperTest {
    @Test
    void mapsSplitNameToStableDisplayName() {
        CustomerEntity entity = new CustomerEntity(
                UUID.fromString("7e5d3b3d-4c8a-4a63-b89b-4d5b3b2e1001"),
                "Nguyen",
                "An",
                "an@example.test",
                true);

        CustomerResponse response = new CustomerResponseMapper()
                .toResponse(entity);

        assertEquals("Nguyen An", response.displayName());
        assertEquals("an@example.test", response.email());
        assertTrue(response.active());
    }
}
```

This test focuses on the output contract regardless of which columns stored the data. Beyond unit tests, save sample responses or OpenAPI schemas and verify them in CI to catch breaking changes early.

## 14. Common Design Mistakes

1. **Serializing entities directly:** the database schema accidentally becomes the API contract.
2. **Sharing one class for request, entity, and response:** clients may update internal fields or receive excessive data.
3. **Renaming API fields to match column names:** every database refactor forces all clients to update.
4. **Spreading mapping logic across Controllers:** the same data gets converted inconsistently across endpoints.
5. **Hiding semantic changes behind old field names:** keeping `price` while changing currency or units is a semantic breaking change.
6. **Dropping old columns too early:** older app versions or background jobs may still read/write them.
7. **Leaving null and optional fields undefined:** clients do not know how to handle absent data.
8. **Skipping contract tests:** serializer or mapper changes can break clients unnoticed by business unit tests.
9. **Versioning APIs for database changes:** conflating internal lifecycles with external contract lifecycles.

## 15. Process for Keeping Contracts Stable

When modifying the storage model, follow this sequence:

1. List all Views, API clients, and consumers using the affected data.
2. Identify the current external contract and fields clients truly depend on.
3. Design the new schema along with a compatible migration strategy.
4. Update repositories, query models, and mappers so they continue producing the old contract.
5. Run mapper tests, controller/serialization tests, consumer contract tests, and migration tests.
6. Deploy using expand-and-contract if multiple versions can coexist.
7. Monitor errors and old-schema usage before removing legacy columns or tables.
8. Version the API only when the external contract genuinely requires a breaking change.

## 16. Conclusion

Keep UI contracts stable as the storage model evolves by separating Persistence Models, Domain Models, Request DTOs, Response DTOs, and View Models by responsibility. Repositories and mappers absorb schema changes; Controllers and Views continue using client-designed contracts.

Contracts require clear field names, data types, nullability, semantics, and error handling. Database changes should roll out via safe migration strategies like expand-and-contract; breaking API changes require versioning and a transition path. Contract tests verify that internal modifications do not unintentionally break active interfaces.
