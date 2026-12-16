# Testing Persistence Adapters with a Database Matching Production

Persistence adapters translate between domain models and concrete storage mechanisms. Testing an adapter needs to confirm that data is mapped properly, queries return the right results, and database constraints are enforced as in the deployment environment. With Clean Architecture, tests invoke the repository port from the application side so that the domain and use cases do not have to depend on JPA, SQL, or a storage framework.

## 1. Choose a test database close to production

Prefer running the exact same database engine and version as production. PostgreSQL behaves differently from H2 in data types, collation, JSON, sequences, locking, transactions, and SQL syntax. A green test on H2 does not guarantee that queries or migrations will run correctly on PostgreSQL.

Testcontainers can launch a database for tests and tear down the container afterward. Pin the image version to match production, load the schema using the same Flyway or Liquibase migrations, and configure timezone, encoding, extensions, or collation if the application relies on them.

| Testing approach | Good for verifying | Limitations |
| --- | --- | --- |
| Mapper unit test | Conversion between domain and persistence objects | Does not test SQL or database behavior |
| Real database via Testcontainers | ORM mapping, queries, constraints, migrations, and transactions | Container startup overhead |
| H2 or mock database | Some fast checks independent of specific SQL | May differ from production behavior |

## 2. Keep persistence models inside the adapter

Consider a repository storing customers. The domain only knows `CustomerRepository` and domain types; the adapter uses Spring Data JPA to work with the `customers` table.

```java
import java.util.Optional;
import java.util.UUID;

// Domain model
record Email(String value) {}
record Customer(UUID id, Email email, String displayName) {}

interface CustomerRepository {
    Optional<Customer> findByEmail(Email email);
    void save(Customer customer);
}
```

The persistence entity and concrete repository belong to the adapter:

```java
import jakarta.persistence.*;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Entity
@Table(name = "customers")
class CustomerRow {
    @Id
    private UUID id;

    @Column(nullable = false, unique = true)
    private String email;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected CustomerRow() {}

    CustomerRow(UUID id, String email, String displayName) {
        this.id = id;
        this.email = email;
        this.displayName = displayName;
    }

    UUID getId() { return id; }
    String getEmail() { return email; }
    String getDisplayName() { return displayName; }
}

interface CustomerJpaStore extends JpaRepository<CustomerRow, UUID> {
    Optional<CustomerRow> findByEmail(String email);
}

@Repository
class JpaCustomerRepository implements CustomerRepository {
    private final CustomerJpaStore store;

    JpaCustomerRepository(CustomerJpaStore store) {
        this.store = store;
    }

    @Override
    public Optional<Customer> findByEmail(Email email) {
        return store.findByEmail(email.value())
            .map(row -> new Customer(
                row.getId(), new Email(row.getEmail()), row.getDisplayName()
            ));
    }

    @Override
    public void save(Customer customer) {
        store.save(new CustomerRow(
            customer.id(), customer.email().value(), customer.displayName()
        ));
    }
}
```

The adapter is responsible for bidirectional mapping. Never return `CustomerRow` out of the adapter or let a use case accept `JpaRepository`; doing so leaks persistence details across the boundary and makes replacing the database harder.

## 3. Spin up a real database in integration tests

The following example uses JUnit 5, Spring Boot Data JPA Test, and Testcontainers PostgreSQL. The datasource configuration is pulled directly from the container:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Testcontainers
@Import(JpaCustomerRepository.class)
class JpaCustomerRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired CustomerRepository customers;
    @Autowired CustomerJpaStore store;
    @Autowired org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager entityManager;

    @Test
    void saves_and_reloads_domain_data() {
        var customer = new Customer(
            java.util.UUID.randomUUID(), new Email("an@example.com"), "An"
        );

        customers.save(customer);
        entityManager.flush();
        entityManager.clear();

        assertEquals(
            Optional.of(customer), customers.findByEmail(new Email("an@example.com"))
        );
    }

    @Test
    void returns_empty_when_email_does_not_exist() {
        assertTrue(customers.findByEmail(new Email("missing@example.com")).isEmpty());
    }

    @Test
    void database_enforces_unique_email_constraint() {
        customers.save(new Customer(
            java.util.UUID.randomUUID(), new Email("same@example.com"), "An"
        ));

        assertThrows(
            org.springframework.dao.DataIntegrityViolationException.class,
            () -> store.saveAndFlush(new CustomerRow(
                java.util.UUID.randomUUID(), "same@example.com", "Binh"
            ))
        );
    }
}
```

This example assumes migrations created the `customers` table and the unique email constraint. In a real project, enable production-like migrations for tests; avoid relying solely on Hibernate auto-DDL if migrations are the deployment contract.

## 4. Verify important persistence behaviors

A round-trip test should write data, flush, clear the persistence context, and then read it back. `flush()` forces the ORM to send SQL statements to the database; `clear()` prevents retrieving the object still cached in memory instead of reading the persisted data. For each adapter, consider these test categories:

- **Mapping:** UUIDs, enums, money, dates/times, relationships, and null values are saved and reloaded accurately.
- **Queries:** filters, pagination, sorting, joins, and search criteria return the right result set.
- **Constraints:** unique, not-null, foreign key, and check constraints reject invalid data.
- **Transactions:** rollbacks leave no partial data behind; multi-record operations preserve atomicity.
- **Concurrency:** optimistic/pessimistic locking or version fields work as designed.
- **Migrations:** the new schema upgrades cleanly from the previous version and stays compatible with the current adapter.

Do not merely check how many times `save()` or `findByEmail()` was called. A mock can confirm that a use case called the right port, but it cannot catch wrong column names, broken mappings, incompatible SQL queries, or missing database constraints.

## 5. Isolate data and keep tests repeatable

Each test needs independent data. You can use transaction rollback after each test when the framework supports it; for tests verifying commits, isolation levels, or multiple connections, create and clean up data under unique keys yourself. Never rely on test execution order or data left behind from prior runs.

Avoid sharing a single database across parallel tests unless data is namespaced or isolated. Use separate schema/container names or unique identifiers. When a test fails, capture enough SQL logs and container diagnostics to investigate, without putting connection secrets or real personal data into CI logs.

## 6. Persistence adapter review checklist

- Tests use a database engine and version matching production.
- Real migrations are applied to create the test schema.
- Tests invoke the repository port and verify data after flush/clear.
- Important queries, mappings, constraints, and persistence errors are tested.
- Transaction rollback and concurrency behavior are tested when the adapter is responsible for them.
- Test data is isolated, cleaned up, and independent of execution order.

A persistence adapter is verified when it accurately converts domain models and enforces the storage contract against a real database. Testcontainers reproduces engine behavior close to production, while the repository boundary keeps business policies independent of persistence technology.
