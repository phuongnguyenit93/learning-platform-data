# Testing GraphQL Queries, Mutations, and Error Responses

> **Chapter:** Service Protocols  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Scope:** Designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. Practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation so the test suite remains stable in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **GraphQL schema**, **query operation**, **mutation operation**, field resolvers, variables, and selection sets from the HTTP transport layer.
2. Read and verify a **GraphQL response** accurately: the **data** field, **errors** array, **path**, **locations**, **extensions**, pre-execution errors, and **partial data** when a field resolver fails.
3. Explain how **nullability** and **non-null error propagation** affect the shape of **data**, especially with lists and nested objects.
4. Use **Spring for GraphQL**, **GraphQlTester**, **HttpGraphQlTester**, JUnit, and PostgreSQL Testcontainers to test queries/mutations against real services, transactions, and databases.
5. Test **variable coercion** errors, business validation, authn/authz, query depth/complexity, N+1/DataLoader, and mutation consistency.
6. Build independent fixtures, verify commit/rollback/idempotency/concurrency, distinguish transport status from GraphQL errors, and organize CI appropriately.

## 1. GraphQL Is a Schema-Driven Query Protocol, Not Just Another REST URL

A REST API might expose **GET /v1/stock/SKU-42** and **POST /v1/reservations**. With GraphQL, clients typically send a query document to a single common endpoint such as **POST /graphql**, while specifying which fields and what shape of data they need.

~~~graphql
query StockDetails($sku: ID!) {
  stock(sku: $sku) {
    sku
    available
    version
  }
}
~~~

Accompanying variables:

~~~json
{
  "sku": "SKU-42"
}
~~~

The GraphQL server validates the query against the **schema**, executes the appropriate **field resolvers**, and builds a response shaped according to the client's requested **selection set**.

~~~mermaid
flowchart LR
    A[GraphQL client] --> B[POST /graphql]
    B --> C[HTTP handler / GraphQL engine]
    C --> S[Schema validation + variable coercion]
    S --> R[Resolver @QueryMapping / @MutationMapping]
    R --> SV[Application service]
    SV --> DB[(PostgreSQL)]
    SV -. If applicable .-> K[(Kafka / external API)]
    R --> X[Execution result: data + errors]
    X --> A
~~~

GraphQL does not eliminate services, transactions, or databases. It adds **a query contract and execution layer** in front of business components. Therefore, integration tests must prove both the **GraphQL contract** and the **real outcomes of the underlying systems**.

### 1.1. Terms That Should Not Be Confused

| Term | Meaning | Example |
|---|---|---|
| **Schema** | Contract of data types, fields, arguments, and nullability | **type Query**, **type Mutation**, **Stock!** |
| **Query operation** | Reading/querying data according to a selection set | **query { stock(...) { available } }** |
| **Mutation operation** | Action that modifies state or causes side effects per the schema | **mutation { reserveStock(...) { ... } }** |
| **Field resolver / data fetcher** | Function that retrieves the value for a field | **@QueryMapping**, **@SchemaMapping** |
| **Variable** | Input values separated from the document | **$sku: ID!**, **{"sku":"..."}** |
| **Scalar** | Leaf type and serialization/coercion rules | **String**, **Int**, **ID**, **Boolean** |
| **Non-null** | Field cannot return null unless error propagation occurs | **available: Int!** |
| **List** | Field returning a list with independent nullability | **[Reservation!]!** |
| **Execution error** | Error while a resolver is executing | DB exception mapped to GraphQLError |
| **Request error** | Query cannot be parsed/validated/coerced | Unknown field, missing non-null variable |
| **GraphQL transport** | HTTP/WebSocket or other transport carrying request/response | **POST /graphql** |

**Do not assume a mutation always creates exactly one transaction** merely because it is named **mutation**. GraphQL defines operation execution rules, whereas **@Transactional** boundaries, commits, retries, and calls to external systems must be designed by the application.

### 1.2. Why Is a 200 Status Not Enough?

A GraphQL response can succeed at the HTTP level while containing resolver errors:

~~~json
{
  "data": {
    "stock": {
      "sku": "SKU-42",
      "available": 3,
      "supplierNote": null
    }
  },
  "errors": [
    {
      "message": "Supplier information is temporarily unavailable",
      "path": ["stock", "supplierNote"],
      "extensions": {
        "code": "SUPPLIER_UNAVAILABLE"
      }
    }
  ]
}
~~~

Here, the **stock.available** field succeeded, while **stock.supplierNote** failed. If a test only asserts HTTP 200 or only checks **data.stock.sku**, it can miss the failure of a field in the selection set.

**Principle:** With GraphQL, test **transport status**, **data shape/value**, **errors**, **extensions**, **nullability**, and **side effects** according to the contract. Never replace all of these with a single HTTP status assertion.

## 2. GraphQL HTTP Request/Response Structure

### 2.1. A GraphQL POST Request

~~~http
POST /graphql HTTP/1.1
Content-Type: application/json
Accept: application/graphql-response+json, application/json

{
  "query": "query Stock($sku: ID!) { stock(sku: $sku) { sku available } }",
  "operationName": "Stock",
  "variables": {
    "sku": "SKU-42"
  }
}
~~~

The common request body structure consists of:

- **query**: GraphQL document as a string.
- **variables**: JSON object mapping variable names to input values.
- **operationName**: name of the operation to execute when the document contains multiple operations; may also be supplied when there is only one operation.
- **extensions**: optional metadata according to the protocol or mechanism agreed upon by both parties.

The **Accept** header should reflect media types supported by the server; **application/graphql-response+json** is the dedicated media type under GraphQL-over-HTTP, while **application/json** is commonly included for compatibility. **The HTTP status rules for pre-execution errors can depend on the negotiated media type, transport implementation, and framework version.** Do not hardcode that every GraphQL error must always return HTTP 200.

### 2.2. Error-Free Response

~~~json
{
  "data": {
    "stock": {
      "sku": "SKU-42",
      "available": 3
    }
  }
}
~~~

When there are no errors, the **errors** field may be absent. The server is not required to emit **"errors":[]**; tests must follow the contract and GraphQL response semantics rather than forcing a response format not required by the specification.

### 2.3. Response with Partial Errors

~~~json
{
  "data": {
    "stock": {
      "sku": "SKU-42",
      "available": 3,
      "supplierNote": null
    }
  },
  "errors": [
    {
      "message": "Supplier service unavailable",
      "locations": [{"line": 1, "column": 50}],
      "path": ["stock", "supplierNote"],
      "extensions": {"code": "SUPPLIER_UNAVAILABLE"}
    }
  ]
}
~~~

Key fields:

- **message**: client-facing error message, without stack traces/SQL/credentials.
- **locations**: position in the document when determinable; line/column numbers shift if the document's line breaks change.
- **path**: field path leading to the error in the execution result, including field name or alias and list index when applicable.
- **extensions**: structured metadata, commonly using **code**, **classification**, and **correlationId** if defined.

For public APIs, it is usually more stable to assert **extensions.code** as the contract rather than matching the entire **message** or line/column numbers without a business reason.

### 2.4. Request Errors Differ from Execution Errors

A **request error** can occur before any resolver is executed:

~~~graphql
query Broken {
  doesNotExist
}
~~~

The field **doesNotExist** does not exist in the schema → validation fails; no database mutation or field resolvers should run from an invalid operation.

Another example:

~~~graphql
query Stock($sku: ID!) {
  stock(sku: $sku) { available }
}
~~~

but the client omits **sku**; this is a request-level coercion error for a required variable, not an **SKU_NOT_FOUND** from the repository.

An **execution error** occurs when a resolver is invoked and fails—for example, querying the supplier service times out, or a mutation is rejected due to insufficient stock.

| Error Class | Origin Point | Data Shape | Evidence Needed in Test |
|---|---|---|---|
| Syntax/parse | GraphQL parser | Usually no **data** | Service/DB not called; errors present |
| Schema validation | Invalid field/argument | Usually no **data** | Operation not executed |
| Variable coercion | Input does not match GraphQL scalar/non-null | Usually no **data** | No side effects |
| Authn/authz | HTTP filter or field-level resolver | Depends on handling layer | Correct status/GraphQL error, no data leak |
| Business validation | Mutation resolver/service | **data** may be null/partial | Error code, no partial writes |
| Downstream failure | DB, Kafka, REST service | May be partial depending on nullability | Do not hide errors, do not falsely claim commit |
| Non-null serialization | Resolver returns null for **!** field | Null bubbling may reach root | Path/errors and data match semantics |

## 3. Nullability and Error Bubbling: A Prerequisite Before Writing Assertions

### 3.1. Meaning of GraphQL Types

| Schema Type | Can Return Null for Field? | Can Contain Null Elements? |
|---|---|---|
| **Stock** | Yes | Not applicable |
| **Stock!** | No | Not applicable |
| **[Stock]** | Yes | Yes |
| **[Stock!]** | Yes | No |
| **[Stock]!** | No | Yes |
| **[Stock!]!** | No | No |

Schema example:

~~~graphql
type Stock {
  sku: ID!
  available: Int!
  supplierNote: String
}

type Query {
  stock(sku: ID!): Stock
  stocks: [Stock!]!
}
~~~

If the **supplierNote** resolver fails, GraphQL can set that field to **null**, preserve **stock.sku** and **stock.available**, and add an entry to **errors**, because **supplierNote: String** is nullable.

If the **available: Int!** resolver returns null or fails, GraphQL cannot keep **available:null** inside a valid Stock according to the schema. The error **bubbles up to the nearest nullable parent**; with **Query.stock: Stock**, the result can be **"stock":null** along with **errors** at path **["stock","available"]**.

If the parent is also non-null, the error continues bubbling up to a nullable ancestor or all the way to **data:null**. That is not a JSON serializer bug; it is GraphQL non-null semantics.

### 3.2. Lists with Failing Elements

~~~graphql
type Query {
  reservations: [Reservation!]!
}
~~~

If a Reservation element cannot be constructed validly and there is no nullable boundary in the list/element path, the error can turn the entire list field into null and continue bubbling depending on the schema. Do not write tests expecting a failing element to automatically be replaced by **null** inside **[Reservation!]!**.

### 3.3. Aliases and Error Paths

~~~graphql
query {
  current: stock(sku: "SKU-42") {
    sku
    supplierNote
  }
}
~~~

When **supplierNote** fails, **path** can be:

~~~json
["current", "supplierNote"]
~~~

rather than **["stock","supplierNote"]**, because the execution path uses the **response name** after the alias. This is important to verify when clients use aliases and when debugging error paths in arrays/nested objects.

### 3.4. A Query Returning No Rows Is Not Necessarily an Error

With schema **stock(sku: ID!): Stock**, finding no row can be valid and return:

~~~json
{
  "data": { "stock": null }
}
~~~

with no **errors**, if the contract specifies that the nullable field represents "not found". If the organization wants to return an **STOCK_NOT_FOUND** error, the resolver must explicitly throw/map an error, and tests must follow that decision. GraphQL does not automatically map a nullable **null** field to HTTP 404 like a REST detail endpoint.

## 4. Defining the GraphQL Contract Before Testing

We use an Inventory Service. Stock data is read from PostgreSQL; the reservation mutation reserves stock inside a DB transaction and prevents duplicate updates via **orderId UNIQUE**. A **supplierNote** field is fetched from another dependency to illustrate **partial errors**; it does not affect available quantity or the reservation transaction.

### 4.1. SDL Schema with Explicit Types and Nullability

Example schema file in **src/main/resources/graphql/inventory.graphqls**:

~~~graphql
type Query {
  stock(sku: ID!): Stock
  reservationsBySku(sku: ID!, first: Int = 20): [Reservation!]!
}

type Mutation {
  reserveStock(input: ReserveStockInput!): ReservationPayload!
}

type Stock {
  sku: ID!
  available: Int!
  version: Int!
  supplierNote: String
}

type Reservation {
  reservationId: ID!
  orderId: ID!
  sku: ID!
  quantity: Int!
  status: String!
}

input ReserveStockInput {
  orderId: ID!
  sku: ID!
  quantity: Int!
}

type ReservationPayload {
  reservationId: ID!
  orderId: ID!
  sku: ID!
  quantity: Int!
  status: String!
}
~~~

Several decisions in this example:

1. **Query.stock** is nullable: a non-existent SKU is returned as null, not automatically as an error.
2. **Stock.available: Int!**: if data cannot be read or the mapper returns null, the error can make the entire **stock** null by bubbling rules.
3. **supplierNote: String** is nullable: a failure in the auxiliary service must not wipe out the remaining stock fields.
4. **reservationsBySku** always returns a list; if none are found, it returns **[]**, not null.
5. **first** has a schema default of 20, but **defaultValue in SDL does not validate range bounds**, so the service still checks **1 ≤ first ≤ 100**.
6. Mutation **reserveStock** returns a **non-null** payload on success. If the resolver throws, GraphQL may return **data:null** because the field sits under **Mutation** and is declared non-null.
7. **ID!** is a GraphQL scalar for identifiers; it does not automatically guarantee that SKU/orderId is a valid UUID or belongs to a business namespace. If structured IDs are needed, validation/custom scalars and tests are required.

This schema is a learning contract; in a real product, the status field might be defined as an enum instead of **String**, in which case schema evolution and client compatibility must be considered.

### 4.2. A Query with Variables and a Selection Set

~~~graphql
query StockDetails($sku: ID!) {
  stock(sku: $sku) {
    sku
    available
    version
  }
}
~~~

Variables:

~~~json
{"sku":"SKU-42"}
~~~

The **supplierNote** field is not requested, so the resolver for that field **does not need to execute**. This is an important difference from a REST controller that always constructs a DTO with every field populated.

A useful integration test should verify:

- Stock from real PostgreSQL is converted to the correct **available/version**.
- The server does not return fields outside the selection set.
- A missing SKU is handled according to the nullable schema.
- No errors occur when querying only valid fields whose dependencies are healthy.

### 4.3. Mutation with an Input Object

~~~graphql
mutation Reserve($input: ReserveStockInput!) {
  reserveStock(input: $input) {
    reservationId
    orderId
    sku
    quantity
    status
  }
}
~~~

Variables:

~~~json
{
  "input": {
    "orderId": "ORD-IT-42",
    "sku": "SKU-42",
    "quantity": 2
  }
}
~~~

Expected **business state** after a successful mutation:

~~~text
Before:
  stock(SKU-42).available = 3
  reservations(ORD-IT-42) = 0

After:
  stock(SKU-42).available = 1
  reservations(ORD-IT-42) = 1
~~~

A mutation test does not just assert that the payload contains **status: RESERVED**. It must **read back from the DB** and prove there are no partial writes or duplicate side effects in error branches.

### 4.4. Business Error Codes Must Be Clearly Defined

Contract example:

| Situation | extensions.code | Data Behavior |
|---|---|---|
| quantity ≤ 0 | **INVALID_QUANTITY** | No DB write |
| insufficient available stock | **OUT_OF_STOCK** | No reservation written; stock unchanged |
| orderId already used with a different payload | **IDEMPOTENCY_CONFLICT** | No second reservation created |
| external supplierNote lookup fails | **SUPPLIER_UNAVAILABLE** | Return remaining stock fields, supplierNote=null |
| Query.stock SKU does not exist | No error per example | **data.stock=null** |
| Field does not exist in schema | GraphQL validation error | Resolver not called, no DB write |
| Variable input missing/wrong type | GraphQL coercion error | No mutation side effects |

**Error codes are a contract deliberately defined by the application**, not built-in codes across the entire GraphQL spec. Codes and messages must be mapped consistently via an exception handler; tests should not assume every **DataIntegrityViolationException** from the database means **OUT_OF_STOCK**.

## 5. PostgreSQL: The Source of Truth for Mutations

### 5.1. Migration for Stock and Reservations

Suppose Flyway creates the following tables via application migrations:

~~~sql
CREATE TABLE stock (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0),
    version INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL UNIQUE,
    sku VARCHAR(100) NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(20) NOT NULL
        CHECK (status = 'RESERVED'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_reservations_sku_created
    ON reservations(sku, created_at DESC, reservation_id DESC);
~~~

**PostgreSQL** enforces unique/FK/CHECK constraints inside the transaction. If a request attempts to reserve more than available, the UPDATE must report failure and the transaction rolls back the reservation marker. If two different requests race for the last unit, the correct decision cannot rely on a cached GET; it must rely on **atomic SQL/locking/versioning**.

### 5.2. Java-Layer Data Types

~~~java
import java.util.UUID;

record StockView(String sku, int available, int version) {}

record ReserveStockInput(String orderId, String sku, int quantity) {}

record ReservationPayload(
    UUID reservationId,
    String orderId,
    String sku,
    int quantity,
    String status
) {}

class InvalidQuantityException extends RuntimeException {
    InvalidQuantityException(int quantity) {
        super("quantity must be positive: " + quantity);
    }
}

class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("insufficient stock for SKU: " + sku);
    }
}

class IdempotencyConflictException extends RuntimeException {
    IdempotencyConflictException(String orderId) {
        super("orderId is used with another payload: " + orderId);
    }
}

class SupplierUnavailableException extends RuntimeException {
    SupplierUnavailableException(String sku) {
        super("supplier lookup temporarily unavailable: " + sku);
    }
}
~~~

These Java records are internal data transfer structures. The GraphQL engine binds **ReserveStockInput** from the SDL input object; the GraphQL serializer only returns the fields selected by the client. Do not confuse **GraphQL Int** (signed 32-bit integer range) with PostgreSQL BIGINT or Java long; when widening business domain types, schema/custom scalars or an appropriate representation design is required.

### 5.3. Query Service Using Real JDBC

~~~java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
class StockQueryService {
    private final JdbcTemplate jdbc;

    StockQueryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    StockView findStock(String sku) {
        List<StockView> rows = jdbc.query(
            """
            SELECT sku, available, version
            FROM stock
            WHERE sku = ?
            """,
            (rs, index) -> new StockView(
                rs.getString("sku"),
                rs.getInt("available"),
                rs.getInt("version")
            ),
            sku
        );
        return rows.stream().findFirst().orElse(null);
    }

    List<ReservationPayload> reservationsBySku(
            String sku, int first) {
        if (first < 1 || first > 100) {
            throw new IllegalArgumentException(
                "first must be between 1 and 100"
            );
        }
        return jdbc.query(
            """
            SELECT reservation_id, order_id, sku, quantity, status
            FROM reservations
            WHERE sku = ?
            ORDER BY created_at DESC, reservation_id DESC
            LIMIT ?
            """,
            (rs, index) -> new ReservationPayload(
                rs.getObject("reservation_id", java.util.UUID.class),
                rs.getString("order_id"),
                rs.getString("sku"),
                rs.getInt("quantity"),
                rs.getString("status")
            ),
            sku, first
        );
    }
}
~~~

With nullable **Query.stock**, missing rows return null; GraphQL produces **stock:null** without an error. With **reservationsBySku: [Reservation!]!**, the service always returns a **List**, including an empty list.

**ORDER BY created_at DESC, reservation_id DESC** makes pagination and list ordering tests more deterministic. If data changes while reading across multiple pages, offset pagination can still duplicate/skip rows; that is a separate problem requiring cursor/keyset pagination and dedicated tests.

### 5.4. Command Service Using a Single Transaction and UNIQUE(order_id)

To prevent duplicate updates, the example uses **INSERT marker first, UPDATE stock second**, keeping both statements in **one PostgreSQL transaction**:

~~~java
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ReservationCommandService {
    private final JdbcTemplate jdbc;

    ReservationCommandService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ReservationPayload reserve(ReserveStockInput input) {
        if (input.quantity() <= 0) {
            throw new InvalidQuantityException(input.quantity());
        }
        if (input.orderId().isBlank() || input.sku().isBlank()) {
            throw new IllegalArgumentException(
                "orderId and sku must not be blank"
            );
        }

        UUID newId = UUID.randomUUID();
        int inserted = jdbc.update(
            """
            INSERT INTO reservations(
                reservation_id, order_id, sku, quantity, status
            )
            VALUES (?, ?, ?, ?, 'RESERVED')
            ON CONFLICT (order_id) DO NOTHING
            """,
            newId, input.orderId(), input.sku(), input.quantity()
        );

        if (inserted == 0) {
            List<ReservationPayload> existing = jdbc.query(
                """
                SELECT reservation_id, order_id, sku, quantity, status
                FROM reservations
                WHERE order_id = ?
                """,
                (rs, index) -> new ReservationPayload(
                    rs.getObject("reservation_id", UUID.class),
                    rs.getString("order_id"),
                    rs.getString("sku"),
                    rs.getInt("quantity"),
                    rs.getString("status")
                ),
                input.orderId()
            );

            ReservationPayload prior = existing.stream()
                .findFirst()
                .orElseThrow(() -> new IllegalStateException(
                    "duplicate orderId without a visible reservation"
                ));

            if (!prior.sku().equals(input.sku())
                    || prior.quantity() != input.quantity()) {
                throw new IdempotencyConflictException(input.orderId());
            }
            return prior; // Equivalent retry: do not deduct stock again.
        }

        int affected = jdbc.update(
            """
            UPDATE stock
            SET available = available - ?,
                version = version + 1
            WHERE sku = ?
              AND available >= ?
            """,
            input.quantity(), input.sku(), input.quantity()
        );
        if (affected != 1) {
            // RuntimeException rolls back the INSERTed marker.
            throw new OutOfStockException(input.sku());
        }

        return new ReservationPayload(
            newId,
            input.orderId(),
            input.sku(),
            input.quantity(),
            "RESERVED"
        );
    }
}
~~~

**Why is this example suitable for integration testing?**

- PostgreSQL **UNIQUE(order_id)** handles two commands sharing the same business key, even when they arrive concurrently.
- **UPDATE ... WHERE available >= quantity** prevents two different commands from racing on stock via naive read-then-write and causing overselling.
- If the UPDATE fails, RuntimeException rolls back the **INSERT reservation** within the same transaction.
- Retrying with the same key and same payload returns the same reservationId without deducting stock a second time.
- Retrying with the same key but a different payload is rejected with a distinct error code.

**Limitations to state explicitly:**

1. If the SKU does not exist, **INSERT reservation** may violate the FK before the UPDATE step; this illustration does not map every SQL exception into an **SKU_NOT_FOUND** code. Do not infer it from the OutOfStock error code.
2. When deadlocks, serialization failures, network timeouts, or failovers occur, the transaction outcome may be uncertain from the client's perspective. A business idempotency key is still needed for retries after uncertain outcomes.
3. This example does not write an outbox/Kafka event yet. If the mutation must emit an event, write an **outbox row in the same transaction**, then verify the publisher/consumer flow in a separate test.
4. Do not call a **@Transactional** method via self-invocation if you expect Spring's proxy-based transaction interceptor to apply.
5. The schema, code, and tests assume PostgreSQL JDBC and a configured Spring Boot application; they are learning patterns for a real project, not a standalone buildable repository.

## 6. Spring for GraphQL: Resolvers and Error Handlers

### 6.1. Controller Mapping Schema Fields

~~~java
import java.util.List;

import org.springframework.graphql.data.method.annotation.Argument;
import org.springframework.graphql.data.method.annotation.MutationMapping;
import org.springframework.graphql.data.method.annotation.QueryMapping;
import org.springframework.graphql.data.method.annotation.SchemaMapping;
import org.springframework.stereotype.Controller;

@Controller
class InventoryGraphQlController {
    private final StockQueryService queries;
    private final ReservationCommandService commands;

    InventoryGraphQlController(
            StockQueryService queries,
            ReservationCommandService commands) {
        this.queries = queries;
        this.commands = commands;
    }

    @QueryMapping
    StockView stock(@Argument("sku") String sku) {
        return queries.findStock(sku);
    }

    @QueryMapping
    List<ReservationPayload> reservationsBySku(
            @Argument("sku") String sku,
            @Argument("first") int first) {
        return queries.reservationsBySku(sku, first);
    }

    @MutationMapping
    ReservationPayload reserveStock(
            @Argument("input") ReserveStockInput input) {
        return commands.reserve(input);
    }

    @SchemaMapping(typeName = "Stock", field = "supplierNote")
    String supplierNote(StockView source) {
        // Demo of a separate dependency failing. Runs only when the
        // query requests the nullable supplierNote field.
        throw new SupplierUnavailableException(source.sku());
    }
}
~~~

**Key points to understand accurately:**

- **@Controller** here serves GraphQL field mappings; it does not declare HTTP endpoints in the style of **@RestController**.
- **@QueryMapping** binds a method to a field on **type Query**, while **@MutationMapping** binds a method to a field on **type Mutation**.
- **@Argument** receives arguments after GraphQL variable coercion. **GraphQL ID** is typically converted to String in Java when bound to a String parameter; interpreting an ID as a UUID/business format requires separate validation if applicable.
- **@SchemaMapping** handles a child field when requested by the selection set; with nullable **Stock.supplierNote**, a failure can produce **partial data**.
- Resolvers call real services; do not mock repositories in a full integration test.
- Spring GraphQL handles mapping according to annotations, schema, and runtime configuration; an application using Kotlin, records/POJOs, or custom scalars with different bindings must be tested against its real code.

The **supplierNote** snippet intentionally always throws to create a partial-error test case. In production, this field might call a real supplier API, and integration tests must decide whether to use a contract stub or real dependency depending on scope.

### 6.2. Error Codes via @GraphQlExceptionHandler

~~~java
import java.util.Map;

import graphql.GraphQLError;
import graphql.GraphqlErrorBuilder;
import graphql.schema.DataFetchingEnvironment;
import org.springframework.graphql.data.method.annotation.GraphQlExceptionHandler;
import org.springframework.graphql.execution.ErrorType;
import org.springframework.web.bind.annotation.ControllerAdvice;

@ControllerAdvice
class InventoryGraphQlErrorAdvice {

    @GraphQlExceptionHandler
    GraphQLError invalidArgument(
            IllegalArgumentException ex,
            DataFetchingEnvironment env) {
        return GraphqlErrorBuilder.newError(env)
            .errorType(ErrorType.BAD_REQUEST)
            .message("GraphQL argument violates the business contract")
            .extensions(Map.of("code", "INVALID_ARGUMENT"))
            .build();
    }

    @GraphQlExceptionHandler
    GraphQLError invalidQuantity(
            InvalidQuantityException ex,
            DataFetchingEnvironment env) {
        return GraphqlErrorBuilder.newError(env)
            .errorType(ErrorType.BAD_REQUEST)
            .message("Quantity must be greater than zero")
            .extensions(Map.of("code", "INVALID_QUANTITY"))
            .build();
    }

    @GraphQlExceptionHandler
    GraphQLError outOfStock(
            OutOfStockException ex,
            DataFetchingEnvironment env) {
        return GraphqlErrorBuilder.newError(env)
            .errorType(ErrorType.BAD_REQUEST)
            .message("Not enough stock for this reservation")
            .extensions(Map.of("code", "OUT_OF_STOCK"))
            .build();
    }

    @GraphQlExceptionHandler
    GraphQLError idempotencyConflict(
            IdempotencyConflictException ex,
            DataFetchingEnvironment env) {
        return GraphqlErrorBuilder.newError(env)
            .errorType(ErrorType.BAD_REQUEST)
            .message("Order ID already used with another payload")
            .extensions(Map.of("code", "IDEMPOTENCY_CONFLICT"))
            .build();
    }

    @GraphQlExceptionHandler
    GraphQLError supplierUnavailable(
            SupplierUnavailableException ex,
            DataFetchingEnvironment env) {
        return GraphqlErrorBuilder.newError(env)
            .errorType(ErrorType.INTERNAL_ERROR)
            .message("Supplier information is temporarily unavailable")
            .extensions(Map.of("code", "SUPPLIER_UNAVAILABLE"))
            .build();
    }
}
~~~

This is an example of **Spring for GraphQL annotated exception handling**. **@ControllerAdvice** does not turn every exception into the same GraphQL error: only exception types matched by a handler receive the defined **code**. Other exceptions may be handled by default resolvers/handlers with generic messages depending on configuration.

**Never leak** SQL, stack traces, dependency hostnames, or technical exception text in the **message** returned to clients. Diagnostic details belong in server logs/traces with a safe correlation ID. Do not rely on the GraphQL engine automatically emitting an organization-defined **extensions.code** field if the application has not mapped it explicitly.

### 6.3. Why Must error.path Be Checked?

With the query:

~~~graphql
query {
  stock(sku: "SKU-42") {
    sku
    available
    supplierNote
  }
}
~~~

if **supplierNote** fails, the handler creates an error at the field resolver's location. Expected contract:

~~~json
{
  "data": {
    "stock": {
      "sku": "SKU-42",
      "available": 3,
      "supplierNote": null
    }
  },
  "errors": [
    {
      "message": "Supplier information is temporarily unavailable",
      "path": ["stock", "supplierNote"],
      "extensions": {
        "code": "SUPPLIER_UNAVAILABLE"
      }
    }
  ]
}
~~~

Depending on the framework, **extensions** may also include fields such as **classification**. Tests should assert published contract fields rather than necessarily snapshotting the entire error JSON if internal metadata or field ordering changes.

### 6.4. Non-Null Mutation Failures

The mutation in the schema is declared as:

~~~graphql
type Mutation {
  reserveStock(input: ReserveStockInput!): ReservationPayload!
}
~~~

If the service throws **OutOfStockException**, the handler maps it to **errors[0].extensions.code = OUT_OF_STOCK**. Because **reserveStock** is non-null, it cannot hold null inside a valid operation **data** object, so the error can bubble to the root and the response typically has **data:null**. Do not rigidly assert **data.reserveStock=null** when the schema declares the field non-null and null bubbling reaches the root.

If you want to support a **success/failure union** payload instead of relying on GraphQL errors for expected business errors, you can design a dedicated **union** or **result object** with matching schema and client fragments. That is a contract choice; this lesson uses **GraphQL errors + extensions.code** for illustration.

### 6.5. Do Not Use HTTP 500 to Distinguish Every GraphQL Error

An **INVALID_QUANTITY** or **OUT_OF_STOCK** error occurring inside a resolver may be represented in GraphQL **errors** on a transport-level successful HTTP response, whereas a malformed query can return HTTP 400 depending on media type/transport. Additionally, an authentication filter can return **401/403** before reaching the GraphQL engine.

Therefore:

1. Check HTTP status when the **transport layer** is part of the contract.
2. Check **errors** when failures are represented by the GraphQL engine as request/execution errors.
3. Check **database state** to verify there are no unintended side effects.
4. When authentication is enabled, ensure tests supply valid credentials and roles before concluding coercion/validation behavior.

## 7. Choosing the GraphQL Testing Layer

### 7.1. Comparing Scope of Proof

| Test Form | Real Components | Strongest Claim | What Is Not Proven |
|---|---|---|---|
| Unit test calling Java service | Service logic; dependencies may be mocked | Calculation rules and exception branches | GraphQL schema, transport, real DB |
| **@GraphQlTest** | GraphQL schema, annotated resolvers, and slice-loaded beans | Field mapping, coercion, error handlers at the GraphQL layer | Real SQL queries if repositories/services are mocked |
| **GraphQlTester** with execution service | GraphQL execution inside JVM | Query document, variables, GraphQL result | HTTP socket if not using HTTP tester |
| **HttpGraphQlTester** + RANDOM_PORT | GraphQL HTTP server, Spring context | Transport, schema, resolvers, services, real DB when configured | Gateway/TLS/external topology if absent |
| Full integration with PostgreSQL Testcontainers | Real DB engine, JDBC, transactions | Query/mutation state and constraints | Kafka side effects if broker is not running |
| System test across multiple services/brokers | Cross-system topology | Cross-system contract, eventual consistency | All production load/failover cases |

**GraphQlTester** is an API for testing operations and GraphQL responses; **HttpGraphQlTester** is a variant that sends requests over HTTP. Use the right tester for the level of evidence required. Never run **@GraphQlTest** with all services mocked and claim database transactions were tested.

### 7.2. When to Use @GraphQlTest?

When you want fast verification that:

- The **stock** query field maps to the right method.
- The **sku** variable binds to the Java argument.
- The **supplierNote** field produces partial errors with valid GraphQL semantics.
- Schema types and field names have no mismatches.
- Exception handlers return published error codes.

Skeleton example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.graphql.GraphQlTest;
import org.springframework.graphql.test.tester.GraphQlTester;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.mockito.Mockito.when;

@GraphQlTest(InventoryGraphQlController.class)
class InventoryGraphQlSliceTest {

    @Autowired GraphQlTester graphQlTester;

    @MockitoBean StockQueryService queries;
    @MockitoBean ReservationCommandService commands;

    @Test
    void queryFieldMapsToResolver() {
        when(queries.findStock("SKU-1"))
            .thenReturn(new StockView("SKU-1", 3, 0));

        graphQlTester.document("""
                query {
                  stock(sku: "SKU-1") {
                    sku available version
                  }
                }
                """)
            .execute()
            .path("stock.available")
            .entity(Integer.class)
            .isEqualTo(3);
    }
}
~~~

**Version note:** The **@MockitoBean** annotation is provided in newer Spring Framework versions (e.g., Spring Framework 6.2+), while older projects may use **@MockBean** depending on their Spring Boot version. This is a slice test skeleton requiring the **spring-graphql-test** dependency and matching Spring Boot setup. If advice beans are excluded by slice filtering, import/include them using the appropriate test slice mechanism; do not assume all production beans are present in **@GraphQlTest**.

## 8. Integration Testing Over Real HTTP and PostgreSQL Testcontainers

### 8.1. Environment Design

The next test suite uses:

- **JUnit Jupiter** for lifecycle and assertions.
- **@SpringBootTest(webEnvironment = RANDOM_PORT)** to start a real HTTP server.
- **HttpGraphQlTester**, built from a **WebClient** targeting **http://localhost:{port}/graphql**.
- **PostgreSQL Testcontainers** supplying dynamic datasource URL/credentials.
- **JdbcTemplate** to seed data and read directly from the DB after mutations, avoiding checks based solely on Java objects.
- Real migrations creating the **stock** and **reservations** tables.

No repositories or services are mocked, so both success and rollback paths exercise real SQL and constraints. If using **spring-boot-starter-web** as the servlet transport, **WebClient** in tests still requires the dependencies needed for the reactive HTTP client; adding WebClient does not force business controllers to switch to WebFlux.

~~~mermaid
flowchart LR
    T[JUnit + HttpGraphQlTester] --> HTTP[Spring Boot HTTP /graphql]
    HTTP --> G[GraphQL schema + execution]
    G --> R[Annotated field resolvers]
    R --> S[Query / Command services]
    S --> JDBC[JdbcTemplate + transaction manager]
    JDBC --> PG[(PostgreSQL Testcontainers)]
    T -. Seed/SQL readback .-> PG
~~~

### 8.2. Does Testing Require a Real HTTP Server?

If you only verify binding or schema resolvers, **GraphQlTester** in a slice can be faster. However, when the contract includes **Content-Type, Authorization headers, HTTP status, proxy routing, or wire protocol**, an HTTP test is required.

The code below uses a RANDOM_PORT server to verify the **application HTTP boundary**. It still does not run an external gateway, TLS termination, or a separate client implementing GraphQL differently; testing those requires additional topology.

### 8.3. Full Integration Test with HttpGraphQlTester

This example assumes the project includes **spring-boot-starter-graphql**, **spring-boot-starter-jdbc**, a Spring Boot application, the SDL schema from Section 4, the services/resolvers/advice from Sections 5–6, the PostgreSQL JDBC driver, and Flyway migrations creating the schema. For HTTP client tests, **spring-graphql-test** and **WebClient** (a compatible Spring WebFlux client dependency) are required; Testcontainers requires the JUnit Jupiter and PostgreSQL modules.

~~~java
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.graphql.test.tester.HttpGraphQlTester;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.web.reactive.function.client.WebClient;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryGraphQlHttpIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    @LocalServerPort int port;
    @Autowired JdbcTemplate jdbc;

    private HttpGraphQlTester graphQl;
    private final String token = UUID.randomUUID().toString();
    private final String sku = "SKU-GQL-" + token;
    private final String orderId = "ORD-GQL-" + token;

    private static final String RESERVE = """
        mutation Reserve($input: ReserveStockInput!) {
          reserveStock(input: $input) {
            reservationId orderId sku quantity status
          }
        }
        """;

    @BeforeEach
    void seed() {
        graphQl = HttpGraphQlTester.create(
            WebClient.create("http://localhost:" + port + "/graphql")
        );
        jdbc.update(
            """
            INSERT INTO stock(sku, available, version)
            VALUES (?, 3, 0)
            """,
            sku
        );
    }

    @AfterEach
    void clean() {
        // Delete reservation before stock due to foreign key.
        jdbc.update(
            "DELETE FROM reservations WHERE sku = ?", sku
        );
        jdbc.update(
            "DELETE FROM stock WHERE sku = ?", sku
        );
    }

    private Map<String, Object> input(int quantity) {
        return Map.of(
            "orderId", orderId,
            "sku", sku,
            "quantity", quantity
        );
    }

    private int available() {
        return jdbc.queryForObject(
            "SELECT available FROM stock WHERE sku = ?",
            Integer.class, sku
        );
    }

    private int version() {
        return jdbc.queryForObject(
            "SELECT version FROM stock WHERE sku = ?",
            Integer.class, sku
        );
    }

    private int reservationCount() {
        return jdbc.queryForObject(
            "SELECT count(*) FROM reservations WHERE order_id = ?",
            Integer.class, orderId
        );
    }

    @Test
    void queryReadsStockThroughRealHttpAndPostgres() {
        graphQl.document("""
                query ReadStock($sku: ID!) {
                  stock(sku: $sku) {
                    sku available version
                  }
                }
                """)
            .variable("sku", sku)
            .execute()
            .path("stock.available")
            .entity(Integer.class)
            .isEqualTo(3);

        graphQl.document("""
                query ReadStock($sku: ID!) {
                  stock(sku: $sku) { sku version }
                }
                """)
            .variable("sku", sku)
            .execute()
            .path("stock.version")
            .entity(Integer.class)
            .isEqualTo(0);
    }

    @Test
    void unknownSkuReturnsNullWithoutGraphQlError() {
        String absentSku = "ABSENT-" + UUID.randomUUID();

        graphQl.document("""
                query ReadStock($sku: ID!) {
                  stock(sku: $sku) { sku available }
                }
                """)
            .variable("sku", absentSku)
            .execute()
            .path("stock")
            .valueIsNull();
    }

    @Test
    void listQueryWithoutRowsReturnsEmptyList() {
        graphQl.document("""
                query ListReservations($sku: ID!) {
                  reservationsBySku(sku: $sku) {
                    reservationId
                  }
                }
                """)
            .variable("sku", sku)
            .execute()
            .path("reservationsBySku")
            .entityList(Map.class)
            .hasSize(0);
    }

    @Test
    void mutationCommitsReservationAndDecreasesStock() {
        graphQl.document(RESERVE)
            .variable("input", input(2))
            .execute()
            .path("reserveStock.orderId")
            .entity(String.class)
            .isEqualTo(orderId);

        assertEquals(1, available());
        assertEquals(1, version());
        assertEquals(1, reservationCount());
        assertEquals(
            2,
            jdbc.queryForObject(
                "SELECT quantity FROM reservations WHERE order_id = ?",
                Integer.class, orderId
            )
        );

        // GraphQL query reading back data after successful mutation.
        graphQl.document("""
                query ListReservations($sku: ID!) {
                  reservationsBySku(sku: $sku, first: 1) {
                    orderId quantity status
                  }
                }
                """)
            .variable("sku", sku)
            .execute()
            .path("reservationsBySku[0].status")
            .entity(String.class)
            .isEqualTo("RESERVED");
    }

    @Test
    void invalidQuantityReturnsBusinessErrorAndNoWrites() {
        var response = graphQl.document(RESERVE)
            .variable("input", input(0))
            .execute();

        response.errors().satisfy(errors -> {
            assertEquals(1, errors.size());
            assertEquals(
                "INVALID_QUANTITY",
                errors.get(0).getExtensions().get("code")
            );
            assertEquals(
                List.of("reserveStock"),
                errors.get(0).getPath()
            );
        });

        assertEquals(3, available());
        assertEquals(0, reservationCount());
    }

    @Test
    void insufficientStockRollsBackReservationMarker() {
        var response = graphQl.document(RESERVE)
            .variable("input", input(4))
            .execute();

        response.errors().satisfy(errors -> {
            assertEquals(1, errors.size());
            assertEquals(
                "OUT_OF_STOCK",
                errors.get(0).getExtensions().get("code")
            );
        });

        assertEquals(3, available());
        assertEquals(0, version());
        assertEquals(0, reservationCount());
    }

    @Test
    void repeatingSameMutationDoesNotDecreaseStockTwice() {
        graphQl.document(RESERVE)
            .variable("input", input(2))
            .execute()
            .path("reserveStock.orderId")
            .entity(String.class)
            .isEqualTo(orderId);

        UUID originalId = jdbc.queryForObject(
            "SELECT reservation_id FROM reservations WHERE order_id = ?",
            UUID.class, orderId
        );
        assertNotNull(originalId);

        graphQl.document(RESERVE)
            .variable("input", input(2))
            .execute()
            .path("reserveStock.reservationId")
            .entity(String.class)
            .isEqualTo(originalId.toString());

        assertEquals(1, available());
        assertEquals(1, version());
        assertEquals(1, reservationCount());
    }

    @Test
    void duplicateIdWithDifferentPayloadIsConflict() {
        graphQl.document(RESERVE)
            .variable("input", input(2))
            .execute()
            .path("reserveStock.orderId")
            .entity(String.class)
            .isEqualTo(orderId);

        var response = graphQl.document(RESERVE)
            .variable("input", input(1))
            .execute();
        response.errors().satisfy(errors -> {
            assertEquals(1, errors.size());
            assertEquals(
                "IDEMPOTENCY_CONFLICT",
                errors.get(0).getExtensions().get("code")
            );
        });

        assertEquals(1, reservationCount());
        assertEquals(1, available());
    }

    @Test
    void nullableSupplierFieldErrorPreservesOtherData() {
        var response = graphQl.document("""
                query SupplierDetails($sku: ID!) {
                  stock(sku: $sku) {
                    sku
                    available
                    supplierNote
                  }
                }
                """)
            .variable("sku", sku)
            .execute();

        response.errors().satisfy(errors -> {
            assertEquals(1, errors.size());
            assertEquals(
                "SUPPLIER_UNAVAILABLE",
                errors.get(0).getExtensions().get("code")
            );
            assertEquals(
                List.of("stock", "supplierNote"),
                errors.get(0).getPath()
            );
        });
        response.path("stock.sku")
            .entity(String.class)
            .isEqualTo(sku);
        response.path("stock.available")
            .entity(Integer.class)
            .isEqualTo(3);
        response.path("stock.supplierNote").valueIsNull();
    }

    @Test
    void queryArgumentOutsideRangeIsHandled() {
        var response = graphQl.document("""
                query TooLarge($sku: ID!) {
                  reservationsBySku(sku: $sku, first: 101) {
                    reservationId
                  }
                }
                """)
            .variable("sku", sku)
            .execute();

        response.errors().satisfy(errors -> {
            assertEquals(1, errors.size());
            assertEquals(
                "INVALID_ARGUMENT",
                errors.get(0).getExtensions().get("code")
            );
        });
        assertEquals(0, reservationCount());
    }
}
~~~

### 8.4. Why Read Back PostgreSQL Instead of Only Inspecting the GraphQL Payload?

In this example, **@Transactional** sits on the application service; the test methods are **not** annotated with **@Transactional**. When the HTTP request/mutation finishes, the service transaction has committed or rolled back according to policy. **JdbcTemplate** reads the database directly:

- Successful mutation: **available drops from 3 to 1**, **version increments**, **exactly one reservation**.
- Out-of-stock mutation: **available stays 3**, **no reservation marker** is committed.
- Retry with the same orderId/payload: **reservationId stays unchanged**, version does not increment again.
- Same orderId with a different payload: correct error code and unchanged state.

If you only assert that GraphQL returns a **ReservationPayload** with status **RESERVED**, you have not proven that the real database committed or that another service can observe the row.

### 8.5. Limitations of This Test

1. **HttpGraphQlTester** sends requests to a real Spring Boot server on localhost; there is no gateway or TLS proxy yet.
2. PostgreSQL Testcontainers is a real dependency; however, there is no Kafka container, so the test does not verify event delivery.
3. The retry test above is **sequential**. It protects normal idempotent replay, not every interleaving when two mutations run concurrently.
4. No authentication starter is present in the example. If the application uses Spring Security, valid test credentials/roles must be sent; never disable security and claim authorization tests passed.
5. The code assumes the datasource and GraphQL schema are configured properly; if the project uses Spring MVC and WebClient, the test dependencies/starters must be compatible with the Spring Boot version.
6. A new JUnit instance per method is the default in JUnit Jupiter; fixtures use test-specific UUIDs so cleanup does not delete another test's data. If you change the test lifecycle or run in shared transactions/parallel, re-evaluate isolation.

### 8.6. Why Not Put @Transactional on the JUnit Class?

With **RANDOM_PORT**, the server handles HTTP requests on a different thread from the JUnit test method. A **test-managed transaction** on JUnit does not cover the transaction inside the HTTP server. If fixture setup INSERTs rows without committing, the server may not see them under PostgreSQL's isolation level.

Conversely, if a test reads back data inside a JUnit transaction, it may observe its own uncommitted changes. Because the goal here is to **prove the mutation committed**, using non-transactional test methods and autocommitted JDBC fixtures is a deliberate choice.

## 9. Testing Errors Before Resolvers Are Called: Syntax, Schema, and Variables

### 9.1. Test Matrix for GraphQL Documents

| Test Case | Query/Variables | Blocking Layer | Key Assertion |
|---|---|---|---|
| Valid query | **stock(sku: "SKU-42")** | Resolver + DB | data.stock correct; no errors |
| Missing required variable | **$sku: ID!** with variables={} | Variable coercion | Errors present; service/mutation not called |
| Null variable | **{"sku":null}** for ID! | Variable coercion | Errors present; does not silently bind empty string |
| Non-existent field selection | **stock { notAField }** | Schema validation | Errors present, no valid data |
| Wrong argument name | **stock(id:"SKU-42")** | Schema validation | Errors present; resolver not executed |
| Wrong scalar type | **quantity:"two"** for Int! | Variable coercion | Reservation not committed |
| Int out of range | **quantity:2147483648** | GraphQL Int coercion | Does not reach business service |
| Type-valid but domain-invalid input | **quantity:0** | Business service | INVALID_QUANTITY; DB unchanged |
| Non-existent data | Valid SKU ID with no row | Resolver/DB | **data.stock=null**, no error per contract |
| Malformed query syntax | Missing brace or selection set | Parser | errors present, no mutation side effects |

**Distinction:** **"two"** is the wrong data type for **Int!**, so GraphQL can reject it before calling **@MutationMapping**. **0** is a valid GraphQL Int, so the service rejects it because quantity must be positive. The two cases should not share the same error-code assertion when the error handler only handles service exceptions.

### 9.2. Raw Testing with WebClient When Observing HTTP Status

**HttpGraphQlTester** focuses on GraphQL results; for request errors there can be multiple HTTP status rules depending on the negotiated media type and server version. When you need to inspect **status, Content-Type, and error body** directly, use an HTTP client to read both status and body without letting **retrieve()** throw an exception before reading 4xx errors.

Additional snippet for the Section 8 integration test class:

~~~java
import java.time.Duration;
import java.util.Map;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

record RawGraphQlReply(int httpStatus, JsonNode body) {}

private RawGraphQlReply rawRequest(
        String document,
        Map<String, Object> variables) {
    return WebClient.create(
            "http://localhost:" + port + "/graphql"
        )
        .post()
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .bodyValue(Map.of(
            "query", document,
            "variables", variables
        ))
        .exchangeToMono(response ->
            response.bodyToMono(JsonNode.class)
                .map(body -> new RawGraphQlReply(
                    response.statusCode().value(), body
                ))
        )
        .block(Duration.ofSeconds(10));
}

@Test
void missingVariableIsRejectedBeforeBusinessMutation() {
    RawGraphQlReply reply = rawRequest("""
        mutation Reserve($input: ReserveStockInput!) {
          reserveStock(input: $input) {
            reservationId
          }
        }
        """, Map.of()); // Omit required input variable.

    assertNotNull(reply);
    assertTrue(reply.body().path("errors").isArray());
    assertTrue(reply.body().path("errors").size() > 0);
    assertFalse(reply.body().has("data"));
    assertEquals(3, available());
    assertEquals(0, reservationCount());
}

@Test
void unknownFieldIsSchemaValidationError() {
    RawGraphQlReply reply = rawRequest("""
        query {
          stock(sku: "SKU-UNKNOWN") { impossibleField }
        }
        """, Map.of());

    assertNotNull(reply);
    assertTrue(reply.body().path("errors").isArray());
    assertTrue(reply.body().path("errors").size() > 0);
    assertFalse(reply.body().has("data"));
    assertEquals(0, reservationCount());
}
~~~

This snippet is an **addition to the test class in Section 8**, requiring the corresponding static assertion imports and Jackson library. **block(Duration)** here lives in the **JUnit test harness**, not in a WebFlux controller/reactive production pipeline; it uses a finite deadline so the test cannot hang indefinitely.

**Why does the example not assert a fixed HTTP status?** It is demonstrating the **GraphQL request error body** and data impact, while status must be pinned to the **specific negotiated media type and transport contract** of your project. In a test intended to guard HTTP status, configure **Accept** with a server-supported media type and assert the exact published status (for example, 400 for certain request errors when using **application/graphql-response+json**). Do not guess HTTP 200/400 as a substitute for the contract.

### 9.3. Do Not Confuse GraphQL Errors with Unhandled Internal Exceptions

If a resolver throws an unmapped exception, Spring GraphQL may return a generic error such as **INTERNAL_ERROR** with a path/correlation ID. That is better than leaking a stack trace, but it is still a **real failure**; do not ignore it just because the HTTP request returned 200.

In tests, check:

- Is the number of errors as expected, or did unexpected errors appear?
- Does the error path point to the field under test?
- Was the stable error code deliberately produced by the application?
- Do other fields in a partial result retain their values?
- Were there zero mutation side effects when the document failed parsing/validation/coercion?

### 9.4. Response Size and Client-Driven Selection Sets

A GraphQL client can request:

~~~graphql
query {
  reservationsBySku(sku: "SKU-42", first: 100) {
    reservationId
    orderId
    sku
    quantity
    status
  }
}
~~~

In tests, verify **first** bounds and output size. Unbounded queries or deep nested traversals can trigger excessive queries and exhaust CPU/DB. **GraphQL introspection** and fragments also affect how queries are written and executed; enforce depth/complexity limits via framework-supported mechanisms if the API is public or serves untrusted clients.

## 10. Deeper Testing of Null Bubbling and Error Paths

### 10.1. Nullable Field Fails While Siblings Remain

With:

~~~graphql
type Stock {
  sku: ID!
  available: Int!
  supplierNote: String
}
~~~

When supplierNote errors, GraphQL can return:

~~~json
{
  "data": {
    "stock": {
      "sku": "SKU-42",
      "available": 3,
      "supplierNote": null
    }
  },
  "errors": [
    {
      "message": "Supplier information is temporarily unavailable",
      "path": ["stock", "supplierNote"],
      "extensions": {"code": "SUPPLIER_UNAVAILABLE"}
    }
  ]
}
~~~

A **sufficiently strong assertion** must check both the error and the surviving data, as shown in **nullableSupplierFieldErrorPreservesOtherData()** in Section 8. If the test only inspects the errors array, the server could accidentally return **data:null** and the test would still pass.

### 10.2. Non-Null Child Failure Can Null Out the Parent

Suppose a resolver for **Stock.available: Int!** throws or returns null, while its parent **Query.stock: Stock** is nullable. The result can be:

~~~json
{
  "data": {
    "stock": null
  },
  "errors": [
    {
      "message": "Stock could not be resolved",
      "path": ["stock", "available"]
    }
  ]
}
~~~

**Do not** assert **data.stock.available=null** as though it were allowed to appear. Non-null propagation removes the invalid parent at the nearest nullable boundary.

With **Query.stock: Stock!** instead of **Stock**, the error can bubble to the root and turn **data** into null. Every change to a **!** marker in the schema is a significant contract change; write contract tests for clients relying on it.

### 10.3. Error Paths in Lists and Aliases

Example GraphQL result path:

~~~json
["orders", 2, "items", 0, "price"]
~~~

indicates the error occurred at **element index 2** of orders, then element index 0 of items, field price. When using an alias:

~~~graphql
query {
  primary: stock(sku: "SKU-42") {
    supplierNote
  }
}
~~~

the expected path can be **["primary","supplierNote"]**. Do not depend on a hardcoded **["stock", ...]** path when the client changed the response name.

### 10.4. Should You Snapshot Entire GraphQL JSON Responses?

Snapshot tests can be useful when schemas/outputs are fixed, but avoid unnecessary coupling to:

- JSON object property order.
- Arbitrary internal error wording.
- GraphQL document line/column numbers when formatting changes.
- Newly generated per-request UUIDs.
- Trace IDs, timestamps, or runtime-only metadata.

A balanced approach: use **field-level assertions** for critical values and structure, verify presence/absence of **errors**, compare **extensions.code/path** per contract, and snapshot selectively for responses tightly controlled by the team.

## 11. Queries, N+1, and DataLoader in GraphQL

### 11.1. Deep Selection Sets Can Cause N+1 SQL Queries

In GraphQL, a **child field** resolver can run once per parent element. If a query fetches 100 reservations and each reservation calls the repository to load Stock, one SQL query for the list plus 100 SQL queries loading stock can create N+1.

Suppose the schema is extended:

~~~graphql
extend type Reservation {
  stock: Stock
}
~~~

And the client selects:

~~~graphql
query {
  reservationsBySku(sku: "SKU-42", first: 100) {
    orderId
    stock {
      sku
      available
    }
  }
}
~~~

If the **stock** resolver queries PostgreSQL per Reservation, total round-trips can grow linearly with the number of items (unless ORM/caching/dedup in the provider reduces them). In practice, many reservations may share one SKU, so N+1 also depends on the number of distinct keys; DB query counts still need measurement.

### 11.2. DataLoader Batching

**DataLoader** can coalesce requests of the same type within a single GraphQL execution, execute a batched query, and map results back to the right source objects/keys. In Spring for GraphQL, you can use **@BatchMapping** or **BatchLoaderRegistry** depending on needs.

Conceptual **@BatchMapping** example after adding **Reservation.stock** to the schema:

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.graphql.data.method.annotation.BatchMapping;
import org.springframework.stereotype.Controller;

@Controller
class ReservationStockBatchResolver {
    private final StockQueryService queries;

    ReservationStockBatchResolver(StockQueryService queries) {
        this.queries = queries;
    }

    @BatchMapping(typeName = "Reservation", field = "stock")
    Map<ReservationPayload, StockView> stock(
            List<ReservationPayload> reservations) {
        // The code below only illustrates the mapping API;
        // it does NOT actually optimize N+1.
        Map<ReservationPayload, StockView> values = new HashMap<>();
        for (ReservationPayload reservation : reservations) {
            values.put(
                reservation,
                queries.findStock(reservation.sku())
            );
        }
        return values;
    }
}
~~~

**Warning:** The example above only demonstrates the **@BatchMapping shape**; it **still executes one query per reservation** and therefore **does not solve N+1**. A proper implementation must collect a set of **distinct SKUs**, query SQL once or in bounded batches:

~~~sql
SELECT sku, available, version
FROM stock
WHERE sku IN (:skuList);
~~~

and then map results by SKU back to each Reservation. With **NamedParameterJdbcTemplate**, you can bind the list safely instead of concatenating SQL from untrusted input. If the list is too large, batch according to parameter/query-plan limits; do not build unbounded IN clauses.

### 11.3. Which Test Proves DataLoader Works?

A test asserting only that GraphQL returns all 100 reservations **does not prove N+1 is fixed**. You must:

1. Seed multiple reservations across several distinct SKUs.
2. Execute a selection set requesting the child field to load.
3. Measure or count SQL statements **belonging to the query under test**, avoiding noise from other tests.
4. Assert each reservation gets the right SKU's data with no cross-request cache leakage.
5. Verify batching/dispatch behavior at the appropriate level; DataLoader usually caches **per request**, so do not treat it as a system-wide Redis cache.

If a test uses Hibernate statistics or a process-wide datasource query counter while tests run in parallel, counts can be noisy. Isolate the workload or instrument the specific repository path before setting thresholds.

### 11.4. Query Complexity and Denial of Service

GraphQL lets clients pick many fields, use aliases, fragments, and nested traversals. An unrestricted query can multiply resolver calls, response size, memory usage, and DB load.

Consider:

- Depth/complexity/node limits using mechanisms supported by the GraphQL Java / Spring GraphQL version in use.
- Mandatory pagination on large list fields.
- Appropriate budgets/timeouts/connection pools and rate limiting.
- Authorization on fields and nested resources, not only root queries.
- Persisted queries/allowlisting when the client model fits.

Integration tests should include a boundary-valid query and an over-limit query, asserting rejection **before side effects occur** or without excessive DB calls; do not check only that the GraphQL parser can read the query.

## 12. Mutation Concurrency, Idempotency, and Transaction Boundaries

### 12.1. Two Different Mutation Requests Can Run Concurrently

GraphQL specifies that top-level mutation fields within **one mutation operation** execute serially. However, **two HTTP requests** sending two separate mutation operations can still be processed **concurrently** by the server.

Therefore, never conclude:

> "Using a mutation guarantees all write requests are serialized and cannot race."

If two different orderIds race to reserve the last unit of stock, the database must protect the invariant:

~~~text
Before:
  SKU-ONE available=1
  reservations ORD-A=0, ORD-B=0

Concurrent:
  mutation reserveStock(ORD-A, SKU-ONE, 1)
  mutation reserveStock(ORD-B, SKU-ONE, 1)

After:
  available=0
  exactly one reservation
  one mutation succeeds, one mutation returns OUT_OF_STOCK
~~~

A test calling A and then B sequentially creates no concurrency, though it remains useful for basic rules.

### 12.2. Testing Two HTTP Requests with a Barrier

The snippet below is an **additional method for the integration test class** in Section 8. It uses raw **WebClient** to capture the body of both successful responses and GraphQL errors. The code requires the corresponding Java/Jackson/HTTP imports.

~~~java
import java.time.Duration;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

record MutationOutcome(boolean success, String errorCode) {}

private MutationOutcome reserveRaw(String id, int quantity) {
    JsonNode json = WebClient.create(
            "http://localhost:" + port + "/graphql"
        )
        .post()
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(Map.of(
            "query", RESERVE,
            "variables", Map.of(
                "input", Map.of(
                    "orderId", id,
                    "sku", sku,
                    "quantity", quantity
                )
            )
        ))
        .exchangeToMono(response ->
            response.bodyToMono(JsonNode.class)
        )
        .block(Duration.ofSeconds(10)); // JUnit worker thread.

    if (json == null) {
        throw new IllegalStateException("No GraphQL response");
    }

    JsonNode receipt = json.path("data").path("reserveStock");
    if (receipt.isObject()) {
        return new MutationOutcome(true, null);
    }

    JsonNode errors = json.path("errors");
    if (!errors.isArray() || errors.isEmpty()) {
        throw new AssertionError("Expected GraphQL errors");
    }
    return new MutationOutcome(
        false,
        errors.get(0).path("extensions")
            .path("code").asText()
    );
}

@Test
void twoDifferentOrdersCannotReserveTheLastUnit()
        throws Exception {
    jdbc.update(
        "UPDATE stock SET available = 1 WHERE sku = ?",
        sku
    );

    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);
    String orderA = "ORD-A-" + UUID.randomUUID();
    String orderB = "ORD-B-" + UUID.randomUUID();

    Callable<MutationOutcome> a = () -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("Barrier timed out");
        }
        return reserveRaw(orderA, 1);
    };
    Callable<MutationOutcome> b = () -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("Barrier timed out");
        }
        return reserveRaw(orderB, 1);
    };

    try {
        Future<MutationOutcome> fa = pool.submit(a);
        Future<MutationOutcome> fb = pool.submit(b);
        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();

        MutationOutcome ra = fa.get(15, TimeUnit.SECONDS);
        MutationOutcome rb = fb.get(15, TimeUnit.SECONDS);

        int successCount =
            (ra.success() ? 1 : 0) +
            (rb.success() ? 1 : 0);
        assertEquals(1, successCount);

        MutationOutcome rejected =
            ra.success() ? rb : ra;
        assertEquals("OUT_OF_STOCK", rejected.errorCode());

        assertEquals(0, available());
        Integer rows = jdbc.queryForObject(
            "SELECT count(*) FROM reservations WHERE sku = ?",
            Integer.class, sku
        );
        assertEquals(1, rows);
    } finally {
        start.countDown();
        pool.shutdownNow();
        pool.awaitTermination(5, TimeUnit.SECONDS);
        // @AfterEach cleans rows by SKU after workers finish.
    }
}
~~~

**Two important points about evidence:**

1. The barrier ensures both tasks are ready before starting the requests together, but **does not guarantee the two transactions overlap exactly at the UPDATE statement**. To test specific lock schedules, add a hook at the transaction/query boundary or PostgreSQL lock instrumentation.
2. If a worker hangs and does not terminate by the deadline, do not proceed to clean up database rows still used by that worker without accounting for races; tear down the isolated test environment or control lifecycle more strictly. In CI practice, timeouts/hangs must fail the suite rather than be hidden.

### 12.3. Two Requests with the Same orderId and Same Payload

Another concurrency scenario:

~~~text
Before: available=3, no reservation for ORD-DUP
When:   two concurrent HTTP mutations with ORD-DUP, SKU, quantity=2
Then:   both can receive the same successful ReservationPayload
        only one reservation is committed
        available=1, version increments only once
~~~

Because of **UNIQUE(order_id)**, two transactions cannot both commit two rows with duplicate orderId. Still, the test must verify both **reservationId** (not just count=1) and that stock actually decreased once. If one request has a different payload, the outcome follows the **IDEMPOTENCY_CONFLICT** contract.

**Never** handle duplicates merely by doing a SELECT before INSERT, because two concurrent requests can both SELECT nothing and then both INSERT. A unique constraint and transaction form the real guard.

### 12.4. Two Root Mutation Fields in One Document Are Not One Atomic Transaction

Consider:

~~~graphql
mutation {
  first: reserveStock(
    input: {
      orderId: "ORD-A",
      sku: "SKU-42",
      quantity: 1
    }
  ) { orderId }

  second: reserveStock(
    input: {
      orderId: "ORD-B",
      sku: "SKU-42",
      quantity: 100
    }
  ) { orderId }
}
~~~

GraphQL execution processes root mutation fields serially, but **each call to a @Transactional service** typically has its own transaction boundary. What can happen:

1. Field **first** commits to PostgreSQL successfully.
2. Field **second** fails due to insufficient stock.
3. The response contains data/errors according to nullability, yet the changes from **first** **do not automatically roll back** just because **second** failed.

If the product needs an atomic business command performing multiple actions, design **one mutation** orchestrating all actions inside one appropriate transaction, instead of relying on clients sending two top-level fields in a single operation.

### 12.5. Non-Null at Mutation Root Also Affects Error Data

In the current schema, **reserveStock: ReservationPayload!**. If one root field fails, null bubbling can make **data:null** and hide the value of the other root field even though it committed. This makes it very dangerous if a client sees **data:null** and assumes **no side effects occurred**.

Tests must separate **GraphQL presentation semantics** from **transaction outcomes**. When a contract needs multiple independent results, consider nullable mutation fields or explicit result objects; regardless of schema changes, rollback must be decided at the real transaction layer.

## 13. Security: HTTP Authentication and Field-Level Authorization

### 13.1. HTTP Filters Can Block Before GraphQL Execution

When Spring Security is enabled, requests to **/graphql** can receive:

- **401** when authentication is missing or invalid, depending on the security entry point.
- **403** when authenticated without permission, depending on configuration.
- GraphQL **errors** when the request passes HTTP security but a field resolver/service checks authorization and denies at the GraphQL layer.

Never assume every permission failure appears in **errors[0]**. If the filter chain rejects the request before the GraphQL engine receives it, the response may not contain a GraphQL execution result at all.

### 13.2. Field-Level Security Matters with Selection Sets

Suppose Stock has a field:

~~~graphql
type Stock {
  sku: ID!
  available: Int!
  version: Int!
  supplierCost: Float
}
~~~

Regular clients may read **available** but not **supplierCost**. Protecting only root **Query.stock** is insufficient if both client groups can call the root query. You must protect the **supplierCost resolver** or data policy in the service.

Tests can send the same query under two roles:

~~~graphql
query {
  stock(sku: "SKU-42") {
    sku
    available
    supplierCost
  }
}
~~~

Expected:

- Authorized user: **supplierCost** per data and policy.
- Unauthorized user: GraphQL error/nullable field or HTTP rejection per contract; **never leak supplierCost value**.
- User from another tenant: cannot read tenant A's stock/relations by swapping **sku** or nested fields.

Never disable security just to make an integration test return 200 and then report authorization tests pass. Use test JWTs or authenticated principals supported by Spring Security, obtaining role/tenant identity from a trusted source.

### 13.3. Do Not Confuse Field Masking with Row-Level Authorization

An application might mask **supplierCost** while accidentally returning another tenant's reservation in **reservationsBySku**. Authorization must be applied to the **queried row set**, not only the serializer or field resolver.

For multi-tenant GraphQL, test at least:

- Tenant A sees only A's rows.
- Tenant B cannot see A's rows even if guessing SKU/ID.
- Nested selections and DataLoader do not share another request's cache and leak data.
- Mutations cannot write to entities belonging to another tenant.

If DataLoader or a Redis cache keys solely by SKU while SKUs can collide across tenants, include tenant identity in the key or enforce global uniqueness explicitly.

### 13.4. Query Complexity Is Also Part of Security

A client can construct a very deep query, many aliases, or repeated selections to multiply resolver calls. It does not have to be an intentional attack: a buggy frontend-generated GraphQL query can also exhaust the DB connection pool.

Tests should cover:

1. Query just under the depth/complexity limit → executes properly.
2. Query exceeding the limit → rejected with the defined error/transport status.
3. Zero database side effects for queries rejected at the validation phase.
4. A valid but data-heavy query remains controlled by pagination/authorization.

**Do not** assume the GraphQL engine automatically enables query cost limits in every Spring Boot version. Instrumentation/limit configuration must be verified in a real environment.

## 14. Mutations, External APIs, and Kafka: Testing the Right Integration Boundaries

### 14.1. Completing a Mutation Does Not Mean All External Systems Are Synchronized

Suppose the Inventory mutation reserves stock and the Order Service needs to be notified:

~~~text
GraphQL reserveStock
    → Spring @Transactional ReservationCommandService
      → PostgreSQL UPDATE stock
      → PostgreSQL INSERT reservation
      → PostgreSQL INSERT outbox_event
    → COMMIT
    → Outbox publisher
    → Kafka reservation.confirmed
    → Order consumer updates order status
~~~

When HTTP GraphQL returns payload **RESERVED**, what does that prove? The contract must state clearly:

- The DB reservation has committed.
- The outbox event was written in the transaction if that is part of the business contract.
- Whether or not there is a guarantee the event has been published to Kafka yet.
- Whether Order Service has processed the event or is still in eventual consistency.

An **HttpGraphQlTester** with real PostgreSQL but **without a Kafka broker/consumer** only tests the DB and GraphQL boundaries. Do not claim cross-service delivery was tested.

### 14.2. Example Mutation Returning Response While Event Is Pending

~~~json
{
  "data": {
    "reserveStock": {
      "reservationId": "d95f97fd-e173-46a4-9714-35bc26001c21",
      "orderId": "ORD-IT-1",
      "sku": "SKU-42",
      "quantity": 2,
      "status": "RESERVED"
    }
  }
}
~~~

This is an example JSON response. Status **RESERVED** in the database can be valid even before Order Service transitions the order to **READY**. If the client requires Order Service's state, a separate API/query or subscription/event channel must clearly reflect how far synchronization has progressed.

### 14.3. GraphQL Errors When Downstream Fails and Side Effects Already Committed

An anti-pattern:

~~~text
reserveStock:
  commit PostgreSQL reservation
  call synchronous HTTP to Order Service
  Order Service times out
  throw GraphQL error ORDER_UNAVAILABLE
~~~

The client sees GraphQL errors and no payload, then retries. Yet the database may **already have committed** before the failure occurred. If the mutation is not idempotent, stock can be deducted twice.

Safer designs depending on the contract:

1. Keep the **transaction boundary** in PostgreSQL for stock/reservation/outbox.
2. Use an **idempotency key** so retries do not create duplicate side effects.
3. Define whether the mutation response means "accepted/committed" or "all downstream steps finished".
4. For asynchronous workflows, use progress statuses and events/outbox; clients can query status later.
5. When the outcome is uncertain, never return a misleading message implying "nothing happened".

**GraphQL errors are not a transaction coordinator.** Adding an error to the response cannot roll back a commit that already happened.

### 14.4. Integration Testing with Real Kafka Requires Multiple Assertions

An extended scenario:

~~~gherkin
Scenario: GraphQL reservation leads to order update via Kafka
  Given stock SKU-IT has available = 3
  And order ORD-IT has no reservation yet
  And Kafka topic/test consumer are isolated
  When GraphQL mutation reserveStock quantity = 2 succeeds
  Then GraphQL response has a reservationId
  And PostgreSQL stock available = 1
  And PostgreSQL has exactly one reservation and outbox event
  And outbox publisher sends event to real Kafka
  And Order consumer processes event to expected state
~~~

Separate pieces of evidence:

- **GraphQL schema:** mutation/field/variable/response are correct.
- **Inventory DB:** transaction commit, constraints, idempotency are correct.
- **Outbox:** event record is created in the same transaction.
- **Kafka:** broker received the event, consumer/test observer shows the matching signal.
- **Order DB:** target system state changed properly.

For asynchronous consumers, use polling with a finite timeout and only declare "fully processed" once a matching signal or state appears. Never put a fixed **Thread.sleep(5000)** and then assert a row: CI can be too fast or too slow. Never take a published Kafka record as proof the consumer processed it.

### 14.5. Testing Replay and Duplicate Events

If an event carries **eventId**:

~~~json
{
  "eventId": "EVT-IT-1",
  "reservationId": "d95f97fd-e173-46a4-9714-35bc26001c21",
  "orderId": "ORD-IT-1",
  "quantity": 2
}
~~~

then the consumer needs an idempotency policy when the event is redelivered. A test can publish the **same eventId twice**, wait for both deliveries to be processed or skipped, and check that state did not change a second time.

**Do not infer exactly-once side effects merely from using Kafka transactions or a single consumer group.** Atomicity between Kafka offsets and the downstream DB must be designed properly; inbox/dedup tables and transactions in the target DB are usually what need testing.

## 15. Schema Evolution and GraphQL Contract Testing

### 15.1. Why Can Schema Changes Break Old Clients?

A client saves a query:

~~~graphql
query {
  stock(sku: "SKU-42") {
    sku
    available
  }
}
~~~

If the server deletes or renames the **available** field, the old client's query fails validation even though the database and application service still work fine.

Compatibility-breaking risks:

- Removing a field/type in use or renaming without deprecation/cutover.
- Changing **Stock** from nullable to non-null or vice versa in a way that alters error bubbling relied upon by clients.
- Making a previously optional argument required.
- Changing scalar types, enum values, or input object fields.
- Removing access to a field a client uses without updating the contract.
- Changing the format/error code of **extensions** used by clients for UI/retry handling.

GraphQL generally encourages **additive schema evolution** and **@deprecated**, yet adding fields or enum values can still affect client code depending on codegen/handling. Contract tests are needed for the actual queries and mutations used by clients.

### 15.2. How Can a Compatibility Check Run?

1. Store a set of **representative GraphQL documents** from web/mobile/service clients in the project's test resources.
2. Against the new schema, validate that those documents remain valid, including required variables and selection sets.
3. Execute key documents against real fixtures or controlled stubs.
4. Check **nullability/data/error codes** that clients depend on.
5. When changing inputs/mutations or business transactions, run integration tests against a real database.
6. During rolling client/server deployments, test **old client ↔ new server** and **new client ↔ old server** according to the committed version compatibility window.

**Passing schema validation** does not prove resolvers work properly against real data; it only proves the operation is valid in types and field names. Tests exercising service/DB paths are still required for critical flows.

### 15.3. Do Not Snapshot Introspection as the Only Check

GraphQL introspection returns schema metadata, but snapshotting a large schema often produces unrelated diffs when upgrading libraries, scalar descriptions, or directives. It also **does not prove transactions, error mapping, or authorization**.

Combine:

- Schema diffing for contract-breaking changes.
- Validation of persisted/client documents.
- JUnit integration tests for queries/mutations/error responses.
- Security tests for fields/tenants.
- Performance tests for DataLoader/query complexity at suitable workloads.

### 15.4. GraphQL over HTTP and Persisted Queries

A system may use **persisted queries** (documents identified by a hash or mapping supported by client/server). Contract tests must then verify:

- Client and server agree on the hash/document.
- Cache/storage for persisted queries has a proper lifecycle.
- Requests without a query body but with a persisted ID are handled per the implemented protocol.
- Forbidden queries or unknown hashes are rejected safely.
- Mutations are not executed twice when a client retries a persisted request with side effects.

Do not assume Spring GraphQL supports a specific persisted query protocol automatically just because the API uses GraphQL. Confirm the project's implementation and configuration.

## 16. Fixtures, Transactions, and Spring TestContext

### 16.1. Fixtures Must Describe Business State Before Each GraphQL Operation

Examples:

| Given | When | Then |
|---|---|---|
| SKU-A available=3, no ORD-A | reserveStock ORD-A qty=2 | Stock=1; one reservation |
| SKU-A available=3 | reserveStock qty=0 | INVALID_QUANTITY, no DB write |
| SKU-A available=3 | reserveStock qty=4 | OUT_OF_STOCK, rollback marker |
| ORD-A reserved qty=2 | Retry ORD-A qty=2 | Same reservationId, available stays 1 |
| ORD-A reserved qty=2 | Retry ORD-A qty=1 | IDEMPOTENCY_CONFLICT, state unchanged |
| SKU-A does not exist | query stock | data.stock=null, no errors |
| Supplier service fails | query includes supplierNote | Partial data and SUPPLIER_UNAVAILABLE |
| Schema lacks field | Query wrong field name | Request validation errors, resolver not run |

Assign **per-test UUID suffixes to sku/orderId**, as in Section 8. During cleanup, delete reservations before stock due to the foreign key. If multiple test classes share a container, do not use global **TRUNCATE** in suites that may run in parallel.

### 16.2. ApplicationContext Caching Differs from DB Fixtures

**Spring TestContext caching** can reuse an **ApplicationContext** when test classes share equivalent configurations. Reusing the context:

- Does not reset PostgreSQL.
- Does not delete reservations or Kafka messages.
- Can fail if connection details still point to a container stopped by a previous class.

When using class-scoped **static @Container**, align **container lifecycle** with the context cache. Use shared containers with appropriate scope, context isolation when needed, or another lifecycle strategy. **@DirtiesContext** only evicts the context with startup cost; it **does not** replace data cleanup.

### 16.3. Test Transaction Rollback Does Not Roll Back a RANDOM_PORT Server

If a JUnit method is annotated with **@Transactional** and seeds an uncommitted row, a RANDOM_PORT server handling GraphQL HTTP on another thread may not see that row. If a mutation commits on the server, rolling back the JUnit transaction also **does not undo** the server's commit.

This is a common cause when:

~~~text
@DataJpaTest reads the fixture
but @SpringBootTest(RANDOM_PORT) querying stock returns null
~~~

The difference may be **transaction visibility and fixture setup**, not the GraphQL schema. Create committed Given state before the request when needed, or intentionally choose an in-process same-transaction test and document its scope.

### 16.4. Do Not Clean Up Before Asynchronous Consumers Finish

If a mutation emits a Kafka event and the test deletes stock/reservation immediately after the HTTP response, the consumer may still be processing and fail because the FK/row no longer exists. You must:

1. Wait for asynchronous side effects belonging to the scenario to reach their expected state.
2. Verify the right number of messages were processed/ignored.
3. Clean up outbox/inbox, reservations, and stock in FK and ownership order.
4. Ensure consumers/topics/groups use isolated namespaces when suites run in parallel.

In tests without Kafka, do not add artificial delayed cleanup; clean only resources actually created by the test.

## 17. Common Errors and Diagnostic Guide

| Symptom | Likely Cause | How to Investigate |
|---|---|---|
| HTTP 200 yet **errors** is populated | Resolver or child field failed | Check path, extensions.code, internal stack trace |
| HTTP 400 before resolver | Parse/validation/coercion or transport policy | Check media type, error body, required variables |
| **data.stock=null** with no errors | Nullable query found no row | Check SKU/fixture and nullable schema |
| **data:null** when a non-null field fails | Non-null bubbling to root | Check `!` markers and error.path |
| Query succeeds without hitting DB | Mocked test slice or active cache | Check GraphQlTester setup and real dependencies |
| Query fetches 100 rows yet DB runs 101 queries | N+1 field resolver | Query counter, DataLoader/BatchMapping |
| Missing variable not caught by service | Coercion happens before resolver | Test request error instead of business exception |
| Error code differs from expected | Advice not loaded or different exception type | Inspect @GraphQlExceptionHandler and nested cause |
| Mutation returns error yet DB changed | Committed before downstream error | Check transaction boundaries, idempotency, outbox |
| Retry creates two reservations | Missing UNIQUE or wrong key | DB schema, two requests, payload fingerprint |
| Two orders reserve last unit | Non-atomic read-check-write | Conditional UPDATE/locks/transaction concurrency test |
| GraphQL error message leaks SQL | Handler passes technical exception | Define safe message/code, internal logs |
| GraphQL test passes alone, suite gets connection refused | Spring context cache vs Testcontainers lifecycle | Check JDBC URL/container and context reuse |
| Mutation fails 403 before coercion test | Spring Security filter blocks it | Send valid auth/roles before testing validation |
| DataLoader returns another tenant's data | Cache key/scope lacks tenant | Enforce row-level authorization and per-request cache |
| Kafka event published yet Order unchanged | Async consumer/not processed yet | Poll real state and ack/inbox/consumer logs |

**A good GraphQL integration test does not collapse every failure into "500".** It identifies which layers the request passed through, whether a GraphQL result was produced, which field an error belongs to, and what the database committed or rolled back.

## 18. Designing the GraphQL Suite for CI

### 18.1. Layering Tests to Balance Speed and Confidence

| Suite | When to Run | Example Tools | Purpose |
|---|---|---|---|
| **Domain/unit** | Every commit/PR | JUnit/Mockito | Quantity rules, pure mapping, pure policies |
| **GraphQL schema/slice** | Every PR | @GraphQlTest + GraphQlTester | SDL, field mapping, variable coercion, resolver errors |
| **Database integration** | Every PR touching persistence | Spring TestContext + PostgreSQL Testcontainers | Transactions, UNIQUE/FK/CHECK, SQL queries |
| **GraphQL HTTP integration** | Every PR or build gate | RANDOM_PORT + HttpGraphQlTester + PostgreSQL | Wire response, query/mutation/error, DB state |
| **Security & contract** | Every auth/schema change | JWT tests + client documents | Tenant/field authorization and backwards compatibility |
| **Concurrency integration** | Appropriate gates | Two HTTP clients + barrier + PostgreSQL | Concurrent retries, overselling, transaction outcomes |
| **Messaging integration** | Critical async flows | Kafka + PostgreSQL Testcontainers | Outbox, consumer, replay, eventual consistency |
| **Resilience/performance** | Pre-release or dedicated env | Fault injection + profiling/load tools | Timeouts, p95/p99, connection pool, gateway/failover |

**You do not need to spin up the entire system for every field-mapping test.** Use @GraphQlTest for speed, while paths affecting inventory or orders need integration tests running through a real database.

### 18.2. Gradle/JUnit Must Run the Right Tasks

A project may place tests in:

~~~text
src/test/java/
  .../InventoryGraphQlSliceTest.java

src/integrationTest/java/
  .../InventoryGraphQlHttpIT.java
  .../ReservationConcurrencyIT.java
~~~

**src/integrationTest/java** only has effect in Gradle when the corresponding source set/JVM Test Suite and task are configured. For example, CI may run:

~~~bash
./gradlew test integrationTest
~~~

This is a **reference command**, not a claim that every project has an integrationTest task. If the build only has **test**, place tests in that source set or configure a separate task. CI must fail when assertions fail; do not enable ignoreFailures on critical gates.

### 18.3. Dependency and Version Management

Dependencies typically needed for the examples:

| Component | Purpose |
|---|---|
| **spring-boot-starter-graphql** | GraphQL execution and Spring GraphQL integration |
| **spring-graphql-test** | GraphQlTester, HttpGraphQlTester |
| **spring-boot-starter-jdbc** | JdbcTemplate, DataSource/transactions |
| **spring-boot-starter-web** or compatible web transport | HTTP endpoint |
| **spring-webflux** or compatible client starter | WebClient used for HttpGraphQlTester tests |
| **spring-boot-starter-test** | JUnit Jupiter, Spring Test, assertions |
| **testcontainers-junit-jupiter** | JUnit lifecycle for containers |
| **testcontainers-postgresql** | PostgreSQL container |
| **org.postgresql:postgresql** | JDBC driver |
| **Flyway/Liquibase** | Schema migrations when used by the project |

Exact artifact/group IDs may vary by Testcontainers major BOM version and Gradle dependency management. Choose versions supported by your Spring Boot/JDK; do not copy an unverified version list into a project.

### 18.4. Keeping Fixtures Non-Flaky in CI

Before running a GraphQL HTTP test:

1. PostgreSQL container is ready and migrations have completed.
2. Fixture **SKU/orderId** values are unique and cannot collide across parallel workers.
3. All Given INSERTs have committed so the HTTP server can see them.
4. No other test method deletes/truncates the same rows in use.
5. Consumers/async tasks belonging to the scenario have completed before cleanup.
6. Timeouts on HTTP/SQL/concurrent workers have reasonable bounds.
7. Tests do not depend on JUnit test class execution order.

When a test needs interleaving, use **barriers/latches in the test harness**, never arbitrary **Thread.sleep** inside production resolvers. On failure, release workers in finally and preserve sufficient logs/traces for diagnosis.

### 18.5. Observability for Better GraphQL Error Diagnosis

For each request, consider logging:

- **Operation name** and a sanitized query/document identifier, rather than logging entire sensitive inputs.
- Correlation/request ID, safe principal/tenant ID.
- Field resolver/error path, error code, and classification.
- Timing, SQL query count, and connection pool utilization per operation.
- Outbox event ID, Kafka publish/consumer lag when messaging exists.
- GraphQL **data:null** caused by non-null bubbling versus a request error with no data.

Never log secrets or variables containing personal data just because GraphQL queries go through a single shared endpoint.

In CI, retain **JUnit XML/test reports**, relevant Spring/GraphQL logs, and container logs on failure. When concurrency tests fail, record thread/transaction IDs or markers sufficient to determine statement ordering rather than just a message like "expected 1 but was 2".

### 18.6. GraphQL Performance Cannot Rely Solely on a JUnit Timeout

A correctness test can set a finite timeout to avoid hanging, yet should not assert "every query completes under 30ms" on a shared CI runner. Latency is affected by Docker startup, CPU contention, cold DB caches, network scheduling, and GC.

For performance, build a dedicated workload:

~~~text
Dataset: 100k reservations, 10k SKUs
Queries: lists of 20/100 rows, with nested fields
Concurrency: 20/100 clients per profile
Metrics: p50/p95/p99, DB query count, connection pool,
         GraphQL resolver count, error rate, GC
~~~

These numbers are **illustrative workloads**, not universal SLAs. If the goal is checking N+1, prioritize SQL query counts and batching evidence; if the goal is API throughput, run controlled environments with a representative traffic mix.

## 19. Practice Exercises

### Exercise A — Distinguishing GraphQL Data and Errors

Given schema:

~~~graphql
type Query {
  order(id: ID!): Order
}

type Order {
  id: ID!
  status: String!
  trackingUrl: String
}
~~~

The **trackingUrl** resolver calls a carrier API that is timing out. Design three tests:

1. Query requesting only **id,status**: does not need to call the carrier API; no errors.
2. Query requesting **id,status,trackingUrl**: trackingUrl=null, data retains id/status, errors has path **["order","trackingUrl"]**.
3. If the schema changes to **trackingUrl: String!**, predict how null bubbling affects **data.order**.

**Passing criterion:** Do not treat HTTP 200 as proof an operation succeeded; inspect both **data** and **errors**.

### Exercise B — Query Variables and Schema Validation

Given:

~~~graphql
query Find($sku: ID!) {
  stock(sku: $sku) {
    sku available
  }
}
~~~

Write a case matrix for:

- Valid SKU with a row.
- Valid SKU with no row.
- Missing sku variable.
- sku=null.
- Passing quantity as a string instead of Int in a mutation.
- Selecting a non-existent field.
- Query using alias **current: stock(...)** and checking the corresponding error path.

For each case, indicate whether the error occurs at **parser, validation, coercion, resolver, or database**. Remember that **GraphQL ID!** does not automatically enforce UUID formatting on SKUs.

### Exercise C — Mutation and Transaction Rollback

Given stock available=3, no orderId ORD-IT. When:

~~~graphql
mutation {
  reserveStock(input: {
    orderId: "ORD-IT",
    sku: "SKU-IT",
    quantity: 5
  }) {
    reservationId status
  }
}
~~~

Design a full integration test using PostgreSQL Testcontainers. Assert:

1. GraphQL error **OUT_OF_STOCK** is returned per contract.
2. **data** is handled according to the mutation field's non-null semantics.
3. PostgreSQL available remains 3, version does not increment.
4. No reservation marker is committed.
5. No outbox event is committed if the application uses a transactional outbox.

Explain why asserting the service exception without reading back the DB is insufficient.

### Exercise D — Retrying Same orderId, Same Payload and Different Payload

Given stock available=3.

~~~text
Call 1: orderId=ORD-A, sku=SKU-A, quantity=2
Call 2: orderId=ORD-A, sku=SKU-A, quantity=2
Call 3: orderId=ORD-A, sku=SKU-A, quantity=1
~~~

Determine:

- Query/mutation result for each call.
- Final reservation count.
- Final stock available/version.
- How the UNIQUE constraint, transaction, and idempotency conflict interact.
- Why storing only a Redis key "processed:ORD-A" should not replace the DB constraint.

Extension: run Call 1 and Call 2 **concurrently** via two GraphQL HTTP clients and prove only one side effect occurs.

### Exercise E — Are Two Root Mutation Fields Atomic?

Client sends:

~~~graphql
mutation {
  a: reserveStock(
    input: {orderId:"A",sku:"SKU-1",quantity:1}
  ) { orderId }

  b: reserveStock(
    input: {orderId:"B",sku:"SKU-1",quantity:999}
  ) { orderId }
}
~~~

Tasks:

1. Distinguish serial execution of root mutation fields from **@Transactional** transaction boundaries.
2. Predict database state if a commits and b fails.
3. Explain why a GraphQL response **data:null** may not prove zero side effects occurred.
4. Design a different mutation if the business requires atomicity across both a and b.

### Exercise F — Detecting N+1

A query returns 100 orders and a nested **customer** field. The server currently runs 101 SQL queries. Design:

- Extended schema and selection set.
- A test fixture containing multiple orders with some duplicate and some distinct customers.
- How to observe SQL counts before/after using DataLoader/@BatchMapping.
- How to batch query with IN parameters and map results to the correct source order.
- Why having **@BatchMapping** while still looping row-by-row inside does not solve N+1.

### Exercise G — Authorization on Nested Fields

GraphQL Query.stock allows normal users to view **available**, while only role **SUPPLY_MANAGER** may view **supplierCost**.

Design security tests:

- Unauthenticated request.
- Authenticated user missing the role.
- User with the required role.
- Tenant B user guessing tenant A's SKU.
- Query not requesting supplierCost.

For each case, indicate whether failures occur at the HTTP filter or GraphQL field resolver, what responses to assert, and how to ensure sensitive data is not leaked via error messages.

### Exercise H — GraphQL + Kafka Outbox

The Inventory mutation commits reservation and outbox; the publisher sends the event to Kafka; the Order consumer updates order status. Design a Given–When–Then verifying:

- Accurate GraphQL payload.
- Atomic DB commit for reservation/stock/outbox.
- Event published and processed by the consumer.
- Retrying the same orderId does not create duplicate business outbox/events beyond policy.
- Replaying the same eventId does not update Order twice.

Specify when PostgreSQL Testcontainers, Kafka Testcontainers, real HTTP clients, and finite-timeout polling are required. Never call a test with a mocked broker proof that real Kafka networking ran.

## 20. GraphQL Integration Test Review Checklist

- [ ] Distinguished query, mutation, SDL schema, arguments, variables, field resolvers, and HTTP transport.
- [ ] Query documents verified for exact fields, selection sets, aliases, and variables.
- [ ] GraphQL results checked for **data** and **errors**; not merely asserting HTTP status 200.
- [ ] When no errors exist, server is not forced to return **errors:[]** unless required by contract.
- [ ] Request errors (parse/validation/coercion) distinguished from resolver execution errors.
- [ ] GraphQL **ID** is not mistaken for a built-in UUID validator.
- [ ] Missing/null/non-null arguments and wrong scalar types have dedicated tests.
- [ ] Nullable/non-null fields, list element nullability, and error bubbling tested accurately.
- [ ] Error paths include field names, aliases, and list indices per execution result; line/column not over-constrained unnecessarily.
- [ ] Error **extensions.code** asserted only where explicitly defined/mapped by the application.
- [ ] Error messages do not leak SQL, stack traces, secrets, or internal system details.
- [ ] Queries finding no row return null or error strictly per schema contract.
- [ ] List queries with no data return [] when declared as **[T!]!**.
- [ ] Successful mutations verified by reading back from real database; not just response payload.
- [ ] Failing mutations roll back stock/reservation/outbox completely per transaction boundary.
- [ ] UNIQUE business key and payload comparison protect idempotency; retries do not deduct stock twice.
- [ ] Concurrent requests tested with barriers/hooks, timeouts, and final database state assertions.
- [ ] Two serial root mutation fields are not assumed to share one DB transaction.
- [ ] Full integration tests use PostgreSQL Testcontainers and real JDBC/ORM, not mocked services/repositories on the target path.
- [ ] @GraphQlTest used for schema/resolver slices, without claiming real DB coverage when services are mocked.
- [ ] HttpGraphQlTester or real HTTP clients used when scope includes protocol/wire contract.
- [ ] Error HTTP statuses asserted per negotiated media type/GraphQL-over-HTTP contract.
- [ ] With Spring Security, authentication/authorization and field/tenant access are thoroughly tested.
- [ ] Query complexity/depth, pagination, DataLoader batching, and N+1 evaluated per workload.
- [ ] DataLoader does not leak data across tenants or requests via improper cache scope.
- [ ] When Kafka exists, outbox/consumer/replay and eventual consistency are tested against a real broker when required.
- [ ] GraphQL schema evolution tests real client queries/mutations per compatibility policy.
- [ ] Fixtures have isolated UUIDs and commit before HTTP requests; cleanup respects FK/async lifecycles.
- [ ] Spring TestContext cache and Testcontainers lifecycle do not leave datasources pointing at stopped containers.
- [ ] JUnit does not use @Transactional in a way that masks commit bugs on a RANDOM_PORT HTTP server.
- [ ] CI runs the right Gradle/JUnit suites, saves sanitized reports/logs, and fails gates when invariants break.
- [ ] Test reports state exact scope of proof; valid GraphQL responses are not equated with completed cross-service workflows.

**Key takeaway:** **GraphQL queries** must be verified against schema, variables, selection sets, and returned data; **mutations** must be verified for transactions, idempotency, and PostgreSQL state after commit; **error responses** must inspect data, errors, path, extensions, and null bubbling rather than HTTP status alone. Combining **JUnit, Spring TestContext, GraphQlTester/HttpGraphQlTester, PostgreSQL Testcontainers, independent fixtures, and controlled concurrency** yields a reliable integration test suite while keeping the boundaries of each layer clear across security, Kafka, external APIs, and CI.
