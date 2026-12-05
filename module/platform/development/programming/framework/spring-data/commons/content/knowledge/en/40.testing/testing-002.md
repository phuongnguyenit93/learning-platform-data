# Why Mock Repositories Do Not Verify Query Derivation or Mapping

## 1. Passing Tests Only Prove What Was Actually Executed

In the **Testing** chapter of **SPRING_DATA_COMMONS**, it is necessary to distinguish testing logic that uses a repository from testing the repository itself. Spring Data provides common abstractions such as Repository, CRUD, derived queries, pagination, and projections, yet each store has its own way of generating queries and performing mapping.

A mock repository does not execute the Spring Data machinery. If a test declares “when this method is called, return that list,” the list comes from the mock configuration, not from a query derived and executed against a store.

~~~text
Unit test with a mock:
Service → Mock repository → Preconfigured test result

Real repository test:
Caller → Repository proxy → Module-specific query creation
       → Execution on store → Result mapping → Domain/projection
~~~

Therefore, a mock can help verify that a service passes the right arguments and handles results properly. It does not by itself prove that:

- A derived query name references a valid domain property.
- Query keywords are supported by the module and store.
- Filtering, sorting, or pagination conditions actually take effect.
- The domain object is written and read back according to the mapping.
- The schema, collection, indexes, or converter configuration are appropriate.

This lesson uses a running example to define the boundary of evidence for each kind of test.

## 2. Query Derivation and Mapping Lie Outside the Mock Path

### Query Derivation

Given a method such as:

~~~java
List<Customer> findByActiveTrueAndEmailAddressContaining(String fragment);
~~~

Real repository infrastructure must recognize the query method, parse its name structure, resolve properties, and create a module-specific query.

In the JPA example later on, the intent is to find active customers whose email address contains a fragment. However, keyword support, string handling, and query limitations must be evaluated within the specific module.

You should not assume that every store supports the exact same set of keywords just because repositories share a common abstraction.

### Mapping

Mapping determines how a domain object is translated to its stored representation and back, for example:

- Which column or field the `emailAddress` property corresponds to.
- How the ID is identified and generated.
- Which constructor or object instantiation mechanism is used when reading.
- How enums, temporal values, or custom types are converted.
- How relationships, embedded data, and references are represented.

Mocks typically return a Java object already constructed by the test. That object never passes through real writing, reading, conversion, or materialization steps.

### Two Different Kinds of Metadata

Derived query names normally express **domain properties**, not physical column names. For example, `emailAddress` might map to `email_address` in the database.

A valid method name does not prove the column mapping is right. Conversely, being able to write and read an entity does not prove a derived query with multiple conditions filters properly.

## 3. Running Example Model

The examples use Java 17, JUnit Jupiter, Mockito, and a JPA variant using Jakarta Persistence. This mapping part is strictly for the relational store example; do not apply JPA annotations directly across all Spring Data modules.

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_account")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "email_address", nullable = false)
    private String emailAddress;

    @Column(name = "active", nullable = false)
    private boolean active;

    protected Customer() {
    }

    public Customer(String emailAddress, boolean active) {
        this.emailAddress = emailAddress;
        this.active = active;
    }

    public Long getId() {
        return id;
    }

    public String getEmailAddress() {
        return emailAddress;
    }

    public boolean isActive() {
        return active;
    }
}
~~~

The `IDENTITY` strategy here assumes the test database and schema support corresponding identity columns. Applications with a different ID mechanism need appropriate mapping rather than copying this configuration verbatim.

~~~java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository extends CrudRepository<Customer, Long> {

    List<Customer> findByActiveTrueAndEmailAddressContaining(String fragment);
}
~~~

The service normalizes the parameter and transforms the results into a list of emails:

~~~java
import java.util.List;

public class CustomerDirectory {

    private final CustomerRepository customers;

    public CustomerDirectory(CustomerRepository customers) {
        this.customers = customers;
    }

    public List<String> activeEmailsContaining(String fragment) {
        if (fragment == null || fragment.isBlank()) {
            throw new IllegalArgumentException("fragment must not be blank");
        }

        return customers
                .findByActiveTrueAndEmailAddressContaining(fragment.trim())
                .stream()
                .map(Customer::getEmailAddress)
                .toList();
    }
}
~~~

The service does not re-filter `active` itself. It relies on the repository's query contract. Therefore, separate evidence is needed that the repository implementation honors that contract.

## 4. What Can a Unit Test with a Mock Verify?

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;

class CustomerDirectoryTest {

    @Test
    void trimsFragmentAndReturnsEmailsFromRepository() {
        CustomerRepository repository = mock(CustomerRepository.class);
        CustomerDirectory directory = new CustomerDirectory(repository);

        when(repository.findByActiveTrueAndEmailAddressContaining("@sample.test"))
                .thenReturn(List.of(new Customer("an@sample.test", true)));

        List<String> result =
                directory.activeEmailsContaining("  @sample.test  ");

        assertThat(result).containsExactly("an@sample.test");
        verify(repository)
                .findByActiveTrueAndEmailAddressContaining("@sample.test");
    }
}
~~~

This test has value for the service logic:

1. The service trims surrounding whitespace from the parameter.
2. The service calls the right dependency with the normalized parameter.
3. The service maps the domain result to email addresses.

However, Mockito was instructed to return a specific `Customer`. No step in the test read data from a store or parsed the query method name.

Even if the stub returned a `Customer` with `active` equal to `false`, the mock would still return that object. The `True` portion of the method name is not a filter that Mockito executes.

Similarly, `verify` proves the mock received a call. It does not prove a database received the right query or that any storage operation occurred.

### Testing Service Error Branches

You can test that an empty fragment causes the service to throw an exception without calling the repository. That tests a genuine input rule of the service without needing a database.

You can configure a mock to throw an exception to test whether the service propagates or reacts according to contract. However, that test does not prove the store would actually throw that exception under a specific condition.

## 5. Counter-Example: Invalid Query Name Still Passes a Mock Test

Suppose a repository has a typo:

~~~java
import java.util.List;
import org.springframework.data.repository.Repository;

interface BrokenCustomerRepository extends Repository<Customer, Long> {

    List<Customer> findByActveTrue();
}
~~~

`Customer` has an `active` property, not an `actve` property. Still, Java allows this method declaration because the method name is a valid identifier.

The following standalone test can still pass:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;

class BrokenCustomerRepositoryMockTest {

    @Test
    void mockDoesNotParseTheDerivedQueryName() {
        BrokenCustomerRepository repository =
                mock(BrokenCustomerRepository.class);

        when(repository.findByActveTrue())
                .thenReturn(List.of(new Customer("an@sample.test", true)));

        assertThat(repository.findByActveTrue()).hasSize(1);
    }
}
~~~

The test only checks the stub's return value. It does not instantiate a Spring Data repository and does not invoke the query derivation infrastructure to resolve `actve`.

Only when a real repository is configured to derive queries from method names does query creation or execution have a chance to detect the invalid property. When the error surfaces can depend on bootstrap mode, query lookup strategy, and the module; do not assume every error appears immediately when the Spring context starts.

`BrokenCustomerRepository` is a standalone counter-example. Do not place it inside the repository scan scope of a valid test configuration unless the goal is to test startup or query-resolution failures.

### Boundaries of Compile-Time Checking

The compiler can detect calls to undeclared methods or arguments of the wrong type. It does not validate the Spring Data semantics of a validly declared method name.

Therefore, the following statements represent distinct conclusions:

~~~text
Code calls the valid Java signature.
Query name resolves to valid properties.
Query is generated properly for the store.
Execution result matches the data.
~~~

Mocks primarily help verify the Java call contract and the behavior of the component consuming that contract.

## 6. Distinguishing Layers of Test Evidence

| Testing approach | Primary evidence | Limitations |
| --- | --- | --- |
| Service with mock repository | Service rules, arguments, result handling, and simulated errors | Does not run query derivation or store mapping |
| Unit test for plain Java converter | Converter transformation algorithm | Does not prove the converter is registered in real mapping |
| Instantiating real repository/context | Part of configuration and metadata can be validated | Does not guarantee every query has been executed |
| Real repository with store | Queries and mapping run against concrete data | Covers only the tested environment, configuration, and data cases |
| Testing with a production-like engine | Increases evidence for dialect, data types, and engine features | Still requires controlling schema, configuration, and operational conditions |

There is no need to abandon unit tests and turn everything into integration tests. Choose the test that matches the claim you want to prove.

For example:

- “The service rejects blank fragments” can be proven with a unit test.
- “Inactive customers do not appear in results” requires executing the real query against a fixture containing inactive customers.
- “`emailAddress` is stored in column `email_address`” requires verifying mapping against the corresponding schema or stored data.

## 7. Designing Fixtures That Expose Bad Queries

If a fixture only contains a single active customer matching the email, a query that omits the `active` condition can still return the expected result.

A good fixture needs decoy data for each condition:

| Email | Active | For fragment `@sample.test` |
| --- | --- | --- |
| an@sample.test | true | Must be returned |
| binh@sample.test | false | Must be excluded by the `active` condition |
| chi@other.test | true | Must be excluded by the `email` condition |
| dung@other.test | false | Matches neither condition |

The chosen data helps distinguish at least three bugs:

- Omitting the `active` condition.
- Omitting the `email` condition.
- Using `OR` logic instead of `AND`.

Assert the exact result set or meaningful values. Only checking “result is not empty” misses many broken query cases.

If a query does not declare sorting, do not assert a default result order. With multiple elements, use order-independent assertions unless ordering itself is part of the contract being tested.

## 8. Testing with a Real JPA Repository

A JPA test slice such as **@DataJpaTest** can provide a persistence-focused environment. Use the imports and configuration matching the project's Spring Boot version.

The example below assumes repositories and entities are scanned properly, the test database has a suitable schema, and JUnit and AssertJ are configured. The injected repository is a real bean, not replaced by a mock.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import jakarta.persistence.EntityManager;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

// Import DataJpaTest from the package matching your project's Spring Boot version.
@DataJpaTest
class CustomerRepositoryIntegrationTest {

    @Autowired
    CustomerRepository customers;

    @Autowired
    EntityManager entityManager;

    @Test
    void selectsOnlyActiveCustomersWithMatchingEmail() {
        customers.save(new Customer("an@sample.test", true));
        customers.save(new Customer("binh@sample.test", false));
        customers.save(new Customer("chi@other.test", true));
        customers.save(new Customer("dung@other.test", false));

        entityManager.flush();
        entityManager.clear();

        List<Customer> result =
                customers.findByActiveTrueAndEmailAddressContaining("@sample.test");

        assertThat(result)
                .extracting(Customer::getEmailAddress)
                .containsExactly("an@sample.test");

        assertThat(result)
                .allMatch(Customer::isActive);
    }

    @Test
    void returnsEmptyWhenNoEmailMatches() {
        customers.save(new Customer("an@sample.test", true));

        entityManager.flush();
        entityManager.clear();

        List<Customer> result =
                customers.findByActiveTrueAndEmailAddressContaining("@missing.test");

        assertThat(result).isEmpty();
    }
}
~~~

In the first test, the query is actually invoked on the real repository, and the fixture contains counter-example data for both conditions.

The `active` assertion aids diagnostics, while the email assertion identifies the exact expected record. Checking only `active` without checking email could still miss a fragment-filtering bug.

### Why Flush and Then Clear?

In the JPA example:

- Flushing synchronizes pending changes in the persistence context to the database according to the provider's mechanism.
- Clearing removes managed entities from the persistence context so the subsequent read does not simply rely on objects held in memory.

This strengthens the evidence that data can be read back through the mapping. Flushing does not mean the transaction has committed.

If the provider uses another level of cache and the goal is to verify the physical read path, you also need to control the relevant cache configuration. Do not treat `clear` as an operation that invalidates all kinds of caches.

With other stores, use the appropriate mechanism; document repositories or reactive repositories do not have an `EntityManager`, `flush`, and `clear` by default.

## 9. Verifying Mapping with a Real Write-and-Read Path

A simple round-trip check:

~~~java
@Test
void readsPersistedCustomerFields() {
    Customer saved =
            customers.save(new Customer("mapped@sample.test", true));

    entityManager.flush();
    Long id = saved.getId();
    assertThat(id).isNotNull();

    entityManager.clear();

    Customer reloaded = customers.findById(id).orElseThrow();

    assertThat(reloaded.getEmailAddress()).isEqualTo("mapped@sample.test");
    assertThat(reloaded.isActive()).isTrue();
}
~~~

This snippet is an additional method inside the integration test class with the dependencies from the previous section.

Obtain the ID from the result of `save` because the save API does not require every implementation to mutate the input object in the same way. Do not predict auto-generated IDs or assume they are always 1.

### A Round Trip Is Not Enough for Every Mapping Requirement

If wrong annotations are used to auto-generate the schema and then the same wrong mapping writes and reads against it, a round trip can still succeed.

For example, the application might be required by migration scripts to use the `email_address` column, while the mapping points to a different name. A schema auto-generated from the mapping can hide incompatibility with the deployment database.

To verify physical requirements, you can add:

- Generating the schema from real migrations and checking the mapping against that schema.
- Writing data and reading the physical representation via SQL or an appropriate native API.
- Inserting fixture rows using the agreed column or field names and reading via the repository.
- Testing converters and specialized data types with meaningful values.

In the JPA example, after `save` and `flush`, you can read the designated column directly:

~~~java
Object storedEmail = entityManager
        .createNativeQuery(
                "select email_address from customer_account where id = ?1")
        .setParameter(1, id)
        .getSingleResult();

assertThat(storedEmail).isEqualTo("mapped@sample.test");
~~~

This addition checks the specific table and column names of the example. It is not store-agnostic query code.

Data types such as timestamps, decimals, or enums require fixtures that verify precision and representation requirements. Constructing an object with the right value in a mock never tests that conversion path.

## 10. Choosing a Suitable Store Environment

An integration test on an alternate database proves behavior in the environment where it ran. It does not automatically prove identical behavior to production.

| Environment component | Differences that can affect results |
| --- | --- |
| Database engine and dialect | Functions, operators, syntax, data types |
| Collation and string settings | Case sensitivity, comparisons, sorting |
| Schema and migrations | Column names, constraints, indexes, default values |
| Transactions and isolation | Data visibility timing, locking, concurrency |
| Extensions or specialized types | JSON, arrays, geospatial, or domain-specific types |
| Mapping and converters | Converter registration, naming strategy, serialization |

Embedded databases are useful for many fast tests, but their similarity to the target environment must be evaluated. When queries or mappings depend on the engine, you can use a test database of the same kind, such as an instance managed by a container.

A container is merely a way to provision the environment. It does not automatically guarantee the exact engine version, migrations, extensions, or production settings.

A test slice can also configure or replace the datasource depending on the version and project setup. Verify which datasource is actually being used when the goal is to run against a specific database.

### For Document and Other Stores

The principles of evidence remain unchanged:

- The repository must be the real implementation of the module under test.
- Queries must actually be invoked.
- Data must flow through real mapping and conversion.
- Results must be compared against fixtures capable of distinguishing defects.

You can use the module's corresponding test slice if supported by your setup. However, do not assume every slice automatically provides a store, transaction rollback, or isolation capabilities like JPA.

When testing a reactive repository, you must subscribe to the pipeline and wait for completion with an appropriate testing tool. Simply creating a publisher and letting the test method return does not prove the query ran.

## 11. Other Commons Features Also Need Execution Evidence

| Feature | What can a mock hide? | Meaningful way to verify |
| --- | --- | --- |
| Derived query | Wrong property, operator, or condition joining | Call the real query with fixtures isolating each condition |
| Sort | Stub returns pre-sorted list even if the store sorts wrongly | Use varied values and declare explicit sorting |
| Pageable | Stub builds a `Page` with arbitrary metadata | Verify page content and matching metadata on real data |
| Slice | Stub sets `hasNext` manually | Use a data volume exceeding the slice size boundary |
| Projection | Fake object skips projection creation | Call the real repository and read the required accessors |
| Query by Example | Mock ignores matchers and conversions | Execute the `Example` with counter-example data for supported matchers |
| Auditing | Test manually sets creator or timestamp | Enable auditing configuration and check the actually persisted values |
| Repository fragment | Mock bypasses the entire custom implementation | Test the real fragment together with the components it depends on |

For paging, do not conclude the implementation always runs a count query solely because the return type is `Page`. If query count is a performance requirement, perform separate measurement or observation.

For sorting and paging, include a stable tie-breaker key when multiple records share the same sort value. Otherwise, results at page boundaries can shift while assertions relying on arbitrary ordering fail to reflect the true contract.

## 12. Testing Patterns That Create a False Sense of Security

### Constructing Return Data That Matches Expectations

When a stub returns an already-filtered list and the test only checks that list, no query is verified. The test can still be useful for service-side processing, but it must be named and scoped accurately.

### Using a Spy While Still Stubbing the Method

If the method under test is stubbed with a preconfigured result, the query creation and execution path can still be bypassed. The word `spy` does not turn a unit test into an integration test.

### Booting a Spring Context While Replacing the Repository with a Mock

Starting the context does not change the nature of calls to a mocked repository. Verify which real dependencies are injected into the component under test.

### Using an In-Memory Fake Repository That Filters Manually

Fakes are useful for testing a service against a simple contract. However, a fake's algorithm is not the store's parser, query translator, or mapping implementation.

If the fake and real code interpret nulls, strings, relationships, or sorting differently, tests against the fake can pass while the real repository fails.

### Checking Only That the Context Starts

A successful startup can catch some configuration and metadata errors. It is no substitute for invoking each meaningful query and checking results. Some errors only surface on lazy query creation, parameter binding, or data reading.

### Cleaning Up Data Inappropriately for the Test Environment

Repository tests require isolation. A JPA test's default rollback is not a universal contract for every module or every async flow.

Depending on the store, you may need an isolated database, collection, namespace, or controlled fixture cleanup mechanism. Never let tests depend on execution order or leftover data from previous runs.

## 13. Organizing the Test Suite Around the Questions to Answer

A practical division:

| Question | Preferred test type |
| --- | --- |
| Does the service reject invalid input? | Unit test without a store |
| Does the service pass the right fragment and process results? | Unit test with a mock repository |
| Does the derived query filter properly? | Real repository with counter-example fixtures |
| Does the domain write and read back properly? | Mapping round trip on the store |
| Does the mapping match the deployment schema? | Real migrations and verifying the required representation |
| Does a query using engine-specific features work? | Integration test on the corresponding engine |
| Does the use case commit or roll back properly? | Service transaction boundary test |

Dividing by question keeps fast tests focused on Java logic and persistence tests focused on paths that mocks cannot prove.

If a test fails, identify which category the failure belongs to: service, query resolution, binding, store execution, result mapping, or environment. Do not adjust a stub to hide a bug in the real implementation.

## 14. Practice Exercises

Using `CustomerRepository` from this lesson:

1. Write a unit test verifying that a blank fragment is rejected before calling the repository.
2. Explain why stubbing an inactive `Customer` does not cause Mockito to filter that object out automatically.
3. Execute the real derived query against a fixture containing both active/inactive records and matching/non-matching emails.
4. Add a case with no matching results.
5. Read the data back after eliminating persistence context influence via the JPA mechanism.
6. Verify the `emailAddress` mapping against the agreed schema and `email_address` column.
7. Change one property in the query method name to a nonexistent name and identify which test layer catches the error.
8. If switching to another store, determine which parts of the test intent stay the same and which infrastructure parts must change.

Your results should state clearly what each test proves. Mock repositories are suitable for isolating logic that consumes a repository; query derivation and mapping must be verified along the real execution path of Spring Data and the corresponding store.
