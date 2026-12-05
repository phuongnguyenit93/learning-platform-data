# PropertyReferenceException and misparsed method names

## 1. What does this error indicate?

In the **Errors and diagnostics** chapter of **SPRING_DATA_COMMONS**, `PropertyReferenceException` typically occurs when the infrastructure resolves a property path and cannot find a component on the domain type under inspection.

With derived queries, the repository method name is part of the query contract. A valid Java identifier is not necessarily a valid query name to Spring Data.

For example:

~~~java
List<Customer> findByEmailAdress(String email);
~~~

If the domain only has the property `emailAddress`, `EmailAdress` is missing the letter `d`. The code may still compile, but when the infrastructure derives a query from the method name, property resolution fails.

An illustrative message may look like:

~~~text
No property 'emailAdress' found for type 'Customer'
~~~

The error may be wrapped in `QueryCreationException`, a bean creation error, or a dependency error. Read both the relevant repository method and the cause chain rather than looking only at the outermost exception.

However, not every `PropertyReferenceException` originates directly from a method name. Property paths in `Sort` or dynamic query mechanisms can also be the source.

## 2. Method names are processed in multiple steps

You can picture derived query creation as:

~~~text
Identify repository and root domain type
  → Identify subject and predicate of the method name
    → Split conditions, operators, and static sort
      → Resolve property paths
        → Build module-specific query
          → Bind parameters and execute against the store
~~~

Commons provides shared parsing components; the store module handles integration and concrete query generation.

`PropertyReferenceException` belongs to the property resolution category. It does not by itself prove that the database lost connection or lacks an index.

Nor should you conclude that successful property parsing guarantees the query will run. Mapping, parameter types, operator support, and store structure can still fail in a later step.

### Valid name example

~~~java
List<Customer> findByEmailAddressAndActiveTrue(String emailAddress);
~~~

The intent can be read as:

| Component | Role |
| --- | --- |
| find | Query kind |
| By | Start of conditions |
| EmailAddress | Property `emailAddress` |
| And | Combines conditions |
| Active | Property `active` |
| True | Boolean condition, no parameter needed for `active` |

Support for query types and keywords must be verified in the specific module. Do not assume every store supports the same set of operations just because they share the repository abstraction.

## 3. Start from the actual root domain

Consider:

~~~java
import org.springframework.data.repository.Repository;

public interface CustomerRepository
        extends Repository<Customer, Long> {

    List<CustomerView> findByEmailAddress(String emailAddress);
}
~~~

The `emailAddress` path is resolved against domain `Customer`, not against the projection type `CustomerView` by default.

If the repository was accidentally declared with a different domain, a method that looks valid for `Customer` may still be invalid for the actual type.

Check:

1. The repository's generic domain type.
2. The ID type.
3. Base interfaces extended by the repository.
4. The domain type recognized by the module.
5. Existing properties and how they are mapped under the model.

Do not rename the method repeatedly when the actual bug is that the repository points to the wrong domain.

### Java properties differ from storage columns or fields

For example, the domain has:

~~~text
Java property: emailAddress
Column name: email_address
~~~

Standard derived queries use the Java property:

~~~java
List<Customer> findByEmailAddress(String emailAddress);
~~~

Do not change it to `Email_address` just because the database uses `snake_case`. Underscores have a special role in property paths, so they can trigger a different parse.

The same applies to fields renamed via mapping annotations in document stores. Derived property paths and physical storage names belong to two different layers.

For explicitly declared queries, naming rules also depend on the query language: entity queries may use domain properties, whereas native queries may use physical names. Do not mix those rules with query derivation.

## 4. Camel case can cause a path to be interpreted differently from intent

Suppose the domain has the structure:

~~~java
class Customer {
    String emailAddress;
    Address address;
    String addressZip;
}

class Address {
    String zipCode;
}
~~~

The intent is to query by `address.zipCode`:

~~~java
List<Customer> findByAddressZipCode(String zipCode);
~~~

A human reader may read `Address + ZipCode`. Yet the property resolution algorithm must look up the path according to the actual name structure.

One way to visualize the process:

1. Try the direct property `addressZipCode`.
2. If not found, split along camel-case boundaries from the right.
3. It may find `addressZip` and continue looking for `code` on the type of `addressZip`.
4. Because `addressZip` is a `String`, `code` does not exist as intended.

The message at that point may say `code` was not found on `String`, even though the author was thinking of `zipCode` on `Address`.

What matters in the error is **the path already traversed**, not only the final token reported missing.

### Use underscores to mark traversal boundaries

You can express it explicitly:

~~~java
List<Customer> findByAddress_ZipCode(String zipCode);
~~~

Here, the underscore marks the boundary between `address` and `zipCode`.

This is a way to delimit property paths, not a requirement to rename the Java field to `address_zipCode`. Keep Java property names in camel case to avoid unnecessary ambiguity.

The module must still support querying along that resolved path. Commons understanding `address.zipCode` does not automatically create a join or reference style unsupported by the store.

## 5. Cases where intent is misparsed without throwing an exception

If `Customer` also has a direct property:

~~~java
String addressZipCode;
~~~

then `AddressZipCode` can resolve to this direct property instead of traversing `address.zipCode`.

In that case, the query may be constructed successfully while filtering on the wrong field relative to business requirements.

Therefore:

~~~text
No PropertyReferenceException
does not mean the method name expresses the intended meaning.
~~~

A good test needs a fixture distinguishing the two paths:

| Customer | address.zipCode | addressZipCode |
| --- | --- | --- |
| A | 70000 | 10000 |
| B | 10000 | 70000 |

If the requirement is to search by `address.zipCode` equal to `70000`, the result must be `A`. A test where both fields hold the same value will not catch the query using the wrong property.

Explicit delimiters and integration tests with contrasting data help detect both unbuildable queries and valid queries with the wrong semantics.

## 6. Trailing operators in names can also create ambiguity

Spring Data recognizes suffixes such as `In`, `Between`, `LessThan`, `IsNull`, `True`, or `IgnoreCase` according to supported grammar.

Common example:

~~~java
List<Customer> findByStatusIn(Collection<CustomerStatus> statuses);
~~~

In this case, `Status` is the property and `In` is the operator.

But if the domain has a property named `checkIn`, the following name may cause confusion with the `In` operator in the `PartTree`-based parser:

~~~java
List<Visit> findByCheckIn(String value);
~~~

The author may want an equality comparison on property `checkIn`, while the parser might read `Check + In` and look for property `check`.

A clearer way to express equality is:

~~~java
List<Visit> findByCheckInIs(String value);
~~~

The `Is` suffix expresses a simple equality comparison, leaving the property as `CheckIn`. Verify against the active model and module.

The lesson is not that every name ending like a keyword is invalid. Read the predicate into property and operator, and confirm the parser builds the expected structure.

### Casing and keyword order

`IgnoreCase`, `OrderBy`, and other keywords must be written according to supported grammar. A casing mistake can turn what was meant to be a keyword into part of the property name.

For example, if `IgnoreCase` is not recognized properly, the parser may search for a longer property name than expected rather than reporting a "misspelled keyword."

When a method becomes hard to read or disambiguate, consider an explicit query or a repository fragment instead of lengthening the name further.

## 7. Do not confuse reserved methods with regular derived queries

Some inherited repository methods carry reserved semantics, such as `findById`. They target the entity's mapped identifier, not merely any property named `id`.

Suppose:

~~~text
Account.pk: the store-mapped identifier.
Account.id: a String business code.
~~~

Repository:

~~~java
public interface AccountRepository
        extends CrudRepository<Account, Long> {

    Optional<Account> findAccountById(String businessId);
}
~~~

With that model:

- The inherited `findById(Long)` targets the identifier `pk`.
- `findAccountById(String)` includes `Account` in the subject, so the query is derived against the `id` property in this example.

Declare identifier mapping using the mechanism suited to the specific module. There is no single identifier annotation that applies identically across all stores.

This can be a behavioral bug that throws no `PropertyReferenceException`: the query runs, yet searches by a different identifier than the author assumed.

Do not fix this by blindly changing the repository's ID type. First establish the true identifier and the business property to query.

## 8. Custom methods routed into query derivation

Not every method declared on a repository is meant to be interpreted as a derived query.

Suppose the application wants a custom search:

~~~java
public interface CustomerLookup {
    List<Customer> searchForDashboard(SearchCriteria criteria);
}

public interface CustomerRepository
        extends CrudRepository<Customer, Long>, CustomerLookup {
}
~~~

If the fragment implementation is not found or not wired properly, the infrastructure may try to process that method as a query method. A name lacking meaningful properties can lead to query creation errors, including `PropertyReferenceException`.

Items to check:

- Does the repository extend the fragment interface?
- Is the implementation detected or configured properly?
- Does the implementation name match the configured postfix convention?
- Do package scanning and dependency injection bring in the right implementation?
- Is there a class name or signature mismatch between interface and implementation?

Under the common fragment convention using the `Impl` postfix, a class named `Adapter` is not guaranteed to be detected as the corresponding implementation. Check the actual configuration.

Do not convert a custom method into a long derived query name just to avoid an error if the requirement truly needs custom logic.

## 9. Explicitly declared queries not recognized

Spring Data has query lookup strategies with different meanings:

| Strategy | General meaning |
| --- | --- |
| CREATE | Create query from method name |
| USE_DECLARED_QUERY | Look up a declared query and fail if missing |
| CREATE_IF_NOT_FOUND | Prefer a declared query; if absent, try deriving from the name |

Specific capabilities and settings belong to the module in use.

A method whose name is unsuitable for derivation can trigger a property error if the author assumed the explicit query was recognized, while the infrastructure fell back to deriving a query from the name.

Check:

1. Which module the `Query` annotation was imported from.
2. Whether the query is attached to the right method.
3. Whether the named query has the exact name and is loaded.
4. Which lookup strategy is active.
5. Whether the repository belongs to the module the author expects.

Spring Data JPA's `Query` annotation and Spring Data MongoDB's `Query` annotation are not the same annotation. Do not look only at the short name in the IDE and assume they are interchangeable.

Do not change the lookup strategy just to hide a wiring error. A new strategy can alter how every repository selects queries.

## 10. `Sort` can also be a source of property errors

Consider a properly named method:

~~~java
List<Customer> findByActiveTrue(Sort sort);
~~~

If the caller passes:

~~~java
Sort.by("email_address");
~~~

while the domain only has property `emailAddress`, an error can happen during sort resolution.

With standard derived queries, express it as:

~~~java
Sort.by("emailAddress");
~~~

Then the module translates the property path to the store's representation.

Custom queries, aliases, or native queries may follow different rules; check the exact API in use. Do not apply one rule about `Sort` to every kind of query.

When an error appears only on a request rather than at startup, inspect dynamic sorts from `Pageable` or query parameters as well, not just method names.

### Static sort in method names

Names like:

~~~java
List<Customer> findByActiveTrueOrderByCreatedAtDesc();
~~~

still require a valid `createdAt` property. A typo in the `OrderBy` section can trigger property errors just like a typo in the filter section.

Distinguish clearly whether the error belongs to:

~~~text
Predicate
Traversal
Static sort
Dynamic sort
~~~

## 11. Read the exception from outside in, then return to the method

An illustrative error chain:

~~~text
BeanCreationException
  → QueryCreationException
    → PropertyReferenceException
~~~

An effective reading process:

1. Locate the repository and method named in the query creation message.
2. Identify the property reported missing.
3. Identify the type on which the parser is looking up that property.
4. Read the traversed path, if shown.
5. Cross-check against the real domain and name splitting.
6. Check whether the property source comes from `Sort` or a dynamic mechanism.

Reading only the last line is not always enough. The last line may mention a nested type, while the offending method sits in the outer wrapper above.

### Interpretation example

~~~text
Missing property: code.
Inspected type: String.
Traversed path: Customer.addressZip.
Method: findByAddressZipCode.
~~~

This evidence points toward `AddressZip + Code` ambiguity, rather than an error in `zipCode` on `Address`.

If you only inspect `Address.zipCode` upon seeing the word `Code`, you may edit the wrong layer without touching the root cause.

## 12. Ordered diagnostic workflow

### Step 1: Identify the failing call

Does the error happen during repository creation, on the first query invocation, or when passing a dynamic sort? Bootstrap mode and query creation strategies can change when the error surfaces.

Do not assume every invalid derived query must stop the application at the exact same moment.

### Step 2: Confirm the domain and properties

Inspect the actual domain type, repository generics, and property path being queried. Check spelling, casing, and nested types.

A property existing in Java does not prove it is a valid queryable attribute under the mapping. A non-persistent field or unsupported relationship can fail at another layer.

### Step 3: Split the method by hand

Write down clearly:

~~~text
Subject: findCustomer
Predicate: EmailAddressAndActiveTrue
Sort: OrderByCreatedAtDesc
~~~

Then match each piece against the module's grammar, instead of reading the name as an English sentence.

### Step 4: Check for ambiguity

Look for a direct property that might take precedence or a camel-case segment that could take a different branch. Use traversal delimiters when appropriate.

### Step 5: Check implementation/query selection

If the method is not meant for derivation, check fragments, query annotations, named queries, and lookup strategy.

### Step 6: Check dynamic name sources

Cross-check `Sort`, `Pageable`, and property strings passed from callers.

### Step 7: Reproduce with a minimal case

Keep just the method and relevant domain parts, then verify whether the error belongs to the parser, mapping, or store. Avoid changing multiple configurations at once.

### Step 8: Verify both initialization and results

Once the exception is gone, invoke the real query with a fixture distinguishing potentially confused fields. Starting up cleanly is not enough to prove the query means the right thing.

## 13. Unit testing parse structure with Commons

You can use `PartTree` to check which property path a method name splits into. This tests the parser without needing to start a store.

Example with JUnit Jupiter and AssertJ:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.data.mapping.PropertyReferenceException;
import org.springframework.data.repository.query.parser.Part;
import org.springframework.data.repository.query.parser.PartTree;

class DerivedPropertyPathTest {

    static class Customer {
        String emailAddress;
        Address address;
        String addressZip;
    }

    static class Address {
        String zipCode;
    }

    @Test
    void underscoreMakesTheNestedPathExplicit() {
        PartTree tree = new PartTree(
                "findByAddress_ZipCode", Customer.class);

        Part part = tree.getParts().iterator().next();

        assertThat(part.getProperty().toDotPath())
                .isEqualTo("address.zipCode");
    }

    @Test
    void typoDoesNotResolveToAnExistingProperty() {
        assertThatThrownBy(() ->
                new PartTree("findByEmailAdress", Customer.class))
                .isInstanceOf(PropertyReferenceException.class);
    }

    @Test
    void ambiguousCamelCaseCanChooseTheWrongPrefix() {
        assertThatThrownBy(() ->
                new PartTree("findByAddressZipCode", Customer.class))
                .isInstanceOf(PropertyReferenceException.class);
    }
}
~~~

The nested models in the test only illustrate property structure for the parser; they are not entities with complete store mapping.

Parser tests verify method splitting, but do not yet prove:

- The operator is supported by the store.
- Mapping and column/field names are right.
- Parameters bind properly.
- The query returns the right data.
- A fragment or declared query is chosen as expected.

Therefore, do not use them as a replacement for all repository integration tests.

## 14. Integration tests need contrasting data

A thorough verification should:

1. Create the module's real repository.
2. Load real domain mapping.
3. Have a fixture distinguishing direct properties from nested paths.
4. Call the exact method with specific arguments.
5. Assert the exact expected IDs or result set.

Example with the two customers `A` and `B` from earlier:

~~~text
Query by address.zipCode = 70000 → only A.
Query by addressZipCode = 70000 → only B.
~~~

If the test only asserts a non-empty result, both queries could pass. Assertions need to distinguish behavior.

Mock repositories do not parse method names. Stubbing a misspelled method can still return configured test results, so it does not verify query derivation.

Add cases for dynamic sorting if the application lets callers choose sort fields. A valid method name does not protect arbitrary property strings passed at runtime.

## 15. Choose the fix according to the cause

| Cause | Appropriate fix |
| --- | --- |
| Spelling or casing error | Align method name with domain property |
| Using column name instead of property | Use the Java property in derived queries |
| Wrong generic domain | Fix repository to point to the right domain and ID |
| Ambiguous traversal | Delimit path clearly or write an explicit query |
| Property collides with a keyword | Express operator explicitly and verify parser |
| Fragment not wired | Fix implementation discovery or wiring |
| Query annotation from wrong module | Use annotation and config for the right module |
| Named query not found | Fix name, declaration location, and loading config |
| Invalid property in dynamic sort | Normalize sort names against the supported contract |
| Valid query with wrong semantics | Fix query intent and add contrasting fixtures |

Do not add a dummy property to the domain just to stop the parser from failing if business logic does not need that property. That can turn an obvious configuration error into a runnable query returning wrong data.

Do not catch `PropertyReferenceException` and return an empty list as if "no results were found." A query structure error is different from a valid query finding no data.

Retrying the same method name with the same metadata usually will not resolve a structural property-resolution error. Fix the underlying structure or metadata source causing the error.

## 16. Things not to infer from the exception

- A `PropertyReferenceException` does not automatically mean a database column is missing.
- The type named in the error is not always the root entity.
- The absence of an exception does not mean the query matches business intent.
- Adding underscores to every method name is not always better.
- A name valid in `PartTree` is not executable by every module.
- A green test using a repository mock does not mean the derived query is valid.
- Not every query creation error is a property error.

Errors from query language, constraints, conversion, or binding can raise different exceptions. Classify by actual cause rather than editing method names when the problem lies in another layer.

## 17. Practice exercises

1. Create a method with a misspelled `emailAddress` and trace the cause chain to the missing property.
2. Build a domain with `address` and `addressZip` and inspect how `AddressZipCode` is parsed.
3. Rewrite the method with `Address_ZipCode` and confirm the path with `PartTree`.
4. Add a direct property `addressZipCode` and use a contrasting fixture to catch a semantically wrong query.
5. Simulate a `Sort` using a column name instead of a property, then fix it to match the contract.
6. Test a custom method: is it handled by a fragment or falling into query derivation?
7. Distinguish the inherited `findById` from a derived method querying a business property `id`.
8. Call the real repository to verify results after fixing the parser error.

Effective diagnosis identifies which property the parser is searching for, on which type, and from which name source. Once the path is right, still verify the query against mapping, store capabilities, and data that clearly tests business intent.
