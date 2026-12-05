# Constructor, accessor, nullability, or converter mismatch with data

## 1. A successful query does not mean object creation succeeded

In the **Errors and diagnostics** chapter of **SPRING_DATA_COMMONS**, distinguish errors in finding data from errors in converting data into application objects.

A store may have returned a storage-wise valid record, yet the application still fails because:

- No suitable constructor or factory could be selected.
- Data could not be bound to constructor parameters.
- A property could not be written or read under the active access strategy.
- `null` reached a position that does not accept `null`.
- No converter exists for the actual data type.
- A converter ran but rejected the value.
- A projection or getter does not match the query result.

Repositories and CRUD are shared abstractions; materialization mechanics, mapping annotations, and native data types still depend on the module/store.

This lesson guides you to pinpoint mismatches between **actual data**, **mapping metadata**, and **domain contracts**, rather than randomly editing constructors or adding setters until the exception vanishes.

## 2. Visualize checkpoints of the read process

~~~text
Raw data from store
  → Identify field/column names and types
    → Convert values as needed
      → Supply arguments to constructor/factory
        → Populate remaining properties
          → Return entity or projection
            → Getters, mappers, and serializers consume the result
~~~

These are checkpoints for diagnosis, not a mandatory internal order across every module. Conversion, instantiation, and property population can interleave depending on the implementation.

Identify where the error occurs:

| Timing | Cause group worth checking |
| --- | --- |
| Metadata/context initialization | Ambiguous creator, invalid mapping |
| Reading a specific record | Actual type, legacy data, `null`, or invalid value |
| After entity creation | Accessor, computed getter, lazy reference |
| Reading a projection | Alias, accessor type, or DTO constructor |
| Serializing a response | Getter, serializer, or stale resource |
| Writing data | Writing converter, property access, or unsupported store type |

Do not change a persistence converter simply because the failure occurred inside the HTTP serializer. Keep the boundary of the issue clear.

## 3. Read exceptions by failure point

Some exception groups you may encounter:

| Error group | What to investigate |
| --- | --- |
| `MappingInstantiationException` | Unable to create an instance under the active mapping mechanism |
| `ConverterNotFoundException` | No matching conversion found between types |
| `ConversionFailedException` | Conversion was attempted but failed to complete |
| `MappingException` | Mapping issue; read the underlying cause |
| `IllegalArgumentException` | Constructor, accessor, or converter may have rejected the value |
| `NullPointerException` | Could stem from an invariant, unboxing, or getter; not from a single cause |
| Provider/driver exception | Can arise before or during materialization |

Exception names and wrapping vary across modules and providers. Do not expect every constructor failure to show the same wrapper chain.

When reading an error, find:

1. The domain or projection type being instantiated.
2. The selected constructor/factory.
3. The relevant property or parameter.
4. The source and target types of conversion.
5. The root cause thrown by domain code or a converter.
6. Which record has the data shape triggering the error.

A `MappingInstantiationException` may merely wrap a constructor rejecting an empty `displayName`. Adding another constructor will not fix that data by itself.

## 4. Example of legacy data mismatching a new model

Suppose a legacy document looks like:

~~~json
{
  "_id": "customer-42",
  "display_name": "Nguyen An",
  "birth_year": null,
  "credit_limit": "1.234,50"
}
~~~

The new model expects:

~~~text
id: String
displayName: required String
birthYear: nullable Integer
creditLimit: value object from a canonical decimal string
~~~

There are several independent potential mismatches:

| Change in code | What to inspect |
| --- | --- |
| Renaming `display_name` to `displayName` in domain | Does the mapping alias still point to the old field? |
| Using `int` for `birthYear` | How is `null` represented or rejected? |
| Turning `creditLimit` into a value object | Does the converter accept the right `String` source type? |
| Accepting only strings like `1234.50` | How is legacy-formatted data `1.234,50` handled? |
| Adding a constructor with new invariants | Do legacy records satisfy the invariant? |

Do not fix everything at once without keeping a reproducible case. Isolate each incompatibility and decide how to handle it according to data policy.

New records created by the current application may read cleanly while historical records fail. This is an important signal of a data compatibility issue, not just a wiring issue.

## 5. Constructors: pick the right creator and arguments

Spring Data mapping modules have mechanisms to pick a constructor or factory from supported metadata. `PersistenceCreator` can be used to designate a creator explicitly where supported.

The example below uses **MongoDB mapping** for concrete illustration:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document("customer_profile")
public class CustomerProfile {

    @Id
    private final String id;

    @Field("display_name")
    private final String displayName;

    @Field("birth_year")
    private final Integer birthYear;

    @Field("credit_limit")
    private final CreditLimit creditLimit;

    @PersistenceCreator
    public CustomerProfile(
            String id,
            String displayName,
            Integer birthYear,
            CreditLimit creditLimit) {

        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException(
                    "displayName is required");
        }

        this.id = id;
        this.displayName = displayName;
        this.birthYear = birthYear;
        this.creditLimit = creditLimit;
    }

    public CustomerProfile(String displayName) {
        this(null, displayName, null, null);
    }

    public String getId() { return id; }
    public String getDisplayName() { return displayName; }
    public Integer getBirthYear() { return birthYear; }
    public CreditLimit getCreditLimit() { return creditLimit; }
}
~~~

`CreditLimit` will be defined in the converter section. The example allows `birthYear` and `creditLimit` to have no value yet, while requiring a valid `displayName`.

This snippet focuses on reading objects that already have an ID in the data. If a new immutable entity needs an ID assigned, use a copy/recreation or wither mechanism supported by the module rather than assuming final fields can always be reassigned.

### Parameter names differ from storage names

The constructor uses `displayName`, the domain property name. The field is mapped to `display_name`.

Do not rename the parameter to `display_name` just because the document uses that name. Let the mapping infrastructure connect domain properties to storage representations via metadata.

A module may need parameter name information in bytecode or supported metadata to bind arguments. When a build drops the required parameter info, a constructor that looks right in source can still fail to bind as expected.

`PersistenceCreator` helps select the creator within mechanisms that support it; the annotation does not automatically fix property names, data types, or missing data.

### Do not add a no-arg constructor reflexively

Adding an empty constructor can:

- Change which creator is selected.
- Shift the flow into property population.
- Permit invalid intermediate states.
- Hide missing-data issues that the previous constructor caught.

Only add one when it fits the design of the module and domain.

### JPA is a case to distinguish

JPA entities are instantiated according to the JPA provider's mechanism and its mapping, including entity constructor requirements. `PersistenceCreator` does not replace that mechanism.

JPA DTO/constructor projections also have their own contracts. Do not take a MongoDB constructor-mapping example and assume it applies verbatim to JPA entities.

## 6. Records and immutable objects still enforce invariants

Records have canonical constructors; modules supporting records can use that information during materialization.

~~~java
public record CustomerSnapshot(
        String id,
        String displayName,
        Integer birthYear) {

    public CustomerSnapshot {
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException(
                    "displayName must not be missing");
        }
    }
}
~~~

If legacy data lacks `displayName`, the canonical constructor can still reject it. Converting a class to a record does not make invalid data valid.

With immutable objects, check:

- Are all needed properties supplied through the creator?
- Do parameter names and types match?
- Is any final property left for a population step that the current mechanism cannot handle?
- Does a wither or copy mechanism return a new instance with the right data?
- Does the caller use the instance returned by the save operation?

Do not assume having all getters guarantees an object can be instantiated. Reading properties and initializing properties are two different capabilities.

## 7. Accessors: know whether the infrastructure uses fields or properties

A domain class having fields, getters, and setters does not mean every module selects the same access strategy.

Options can include:

~~~text
Direct field read/write.
Getter/setter invocation.
Supplying values via constructor.
Creating copies via supported immutable mechanisms.
~~~

What needs checking is the strategy **actually in effect**.

### Getters not reflecting fields directly

For example:

~~~java
public String getDisplayName() {
    return displayName.strip();
}
~~~

If `displayName` is `null`, the getter throws an error even though mapping already created the object. The stack trace may then wind through a DTO mapper or serializer.

Do not conclude the constructor is broken just because the object failed to serialize.

A getter can also return a different type or value from the field metadata relies on. With property access, this can affect conversion or persisted values.

### Setters with validation or side effects

If mapping uses setters, checks inside a setter may fire when reading data. A historical value invalid under new rules can be rejected there instead of in the constructor.

Decide whether the domain intends to:

- Reject invalid data.
- Transform legacy data through a compatibility path.
- Or migrate data before reading with the new model.

Do not delete validation just to let bad data pass without defining the semantics.

### Inheritance and same-named properties

A subclass with a same-named property of a different type or an incompatible getter can confuse metadata.

When an error reports an unexpected target type, inspect superclasses, shadowed properties, and selected accessors, not only the field in the currently open file.

## 8. Nullability: missing field, `null`, and default values are three different things

Distinguish:

| Data | Possible meaning |
| --- | --- |
| Field absent | Data from an older version or property not yet written |
| Field with value `null` | May represent unknown or unconfigured |
| Empty string | Has a string value, though potentially invalid |
| Number `0` | A concrete numeric value, not automatically synonymous with unknown |

Stores and mappings can handle missing vs. `null` differently. If the distinction matters, inspect field presence in the raw representation.

### Primitives and wrappers

If `birthYear` can be unknown, `Integer` can represent `null`; `int` cannot represent that state.

Depending on the mapping mechanism, passing `null` to a primitive may fail or fall back to a default behavior. Do not rely on assuming every case throws the exact same exception.

Turning `null` into `0` just to stop an error can create a meaningless birth year. Default values require an explicit policy, not a technical workaround.

### Annotations do not automatically enforce all constraints

A Java nullability annotation does not automatically create a database constraint. Conversely, a store constraint does not explain every possible null in projections or legacy data.

Bean Validation also runs only at points where validation infrastructure is actually enabled. Do not assume every materialization pass automatically executes every validation annotation.

### `Optional` on a repository does not guard every property

`Optional<CustomerProfile>` can express the absence of a matching record. It does not guarantee that properties inside `CustomerProfile` are all non-null.

A query finding a record that fails to materialize is still a mapping error, not `Optional.empty()` meaning "not found."

With Kotlin, parameter nullability and default values may participate in mapping as supported by the module. Check specific metadata and contracts; do not treat default parameters as an automatic repair for all invalid data.

## 9. Converters: match the actual source type before rewriting logic

Suppose `credit_limit` needs to be stored as a canonical decimal string, such as `1234.50`.

Value object:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public record CreditLimit(BigDecimal amount) {

    public CreditLimit {
        Objects.requireNonNull(amount, "amount");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                    "Credit limit cannot be negative");
        }

        amount = amount.setScale(2, RoundingMode.UNNECESSARY);
    }
}
~~~

The example policy requires a non-negative value representable with two decimal places without lossy rounding.

Reading converter:

~~~java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public class CreditLimitReadConverter
        implements Converter<String, CreditLimit> {

    @Override
    public CreditLimit convert(String source) {
        return new CreditLimit(new BigDecimal(source));
    }
}
~~~

Writing converter:

~~~java
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class CreditLimitWriteConverter
        implements Converter<CreditLimit, String> {

    @Override
    public String convert(CreditLimit source) {
        return source.amount().toPlainString();
    }
}
~~~

Converters must be registered via the module's custom conversions mechanism. Direction annotations alone do not prove the active configuration registered them.

### Separate failure types

| Actual data | Potential failure mode |
| --- | --- |
| String `1234.50` | Matches illustrative converter |
| String `1.234,50` | Does not match expected `BigDecimal(String)` format |
| Non-numeric string | Conversion logic rejects it |
| Store native number | May not match a converter with `String` source type |
| Nested document | Needs different mapping/conversion or migration |
| `null` | Check whether infrastructure skips or applies a policy |

If a converter is never picked because the source type differs, editing the body of `convert(String)` will not fix that call path.

If the converter is called and throws `NumberFormatException`, that differs from `ConverterNotFoundException`. Read both the source type and the formatted value, not just the field name.

### Do not normalize numbers ambiguously

Blindly stripping dots and commas can alter meaning. A string might follow another locale convention or already be a canonical decimal.

If supporting legacy data, define accepted formats and clear disambiguation rules. If meaning cannot be determined reliably, handle that data via policy rather than guessing.

Do not use `double` as a default intermediate step for data needing decimal precision.

## 10. Reading right is not enough: check the writing representation too

A reading converter may accept new data while the writing converter writes out a different shape.

For example:

~~~text
Expected read: String.
Actual write: object/document containing amount.
~~~

A round trip through the same mapping can hide mismatches if both directions use a representation that breaks the agreed contract.

Verify:

1. The domain value after reading.
2. The raw representation after writing.
3. Ability to read data from prior versions.
4. Precision and semantics after a round trip.

An overly broad converter can affect many properties beyond the one being fixed. Use specific domain types and explicit conversion directions where appropriate.

For time values, also specify timezone and precision policies. Legacy timestamps without timezones do not denote a single `Instant`; relying on the host's default timezone can produce different results across environments.

## 11. Projections can have their own errors even when entity mapping is valid

Suppose the entity reads cleanly, yet a projection declares:

~~~java
public interface CustomerView {
    String getDisplayName();
    int getBirthYear();
}
~~~

If `birthYear` is `null` in the data, the `int` accessor cannot represent that value. The error may appear only when invoking the getter.

With explicit or native queries, aliases can also mismatch projection accessors. For example, the result carries `display_name` while the projection mechanism expects `displayName` under that query style's contract.

Check:

- Alias names.
- Accessor return types.
- Nullability.
- Actual data types returned by the driver/provider.
- DTO projection constructor and parameter order/metadata if applicable.

Alias rules for one query type are not universal across all stores. Do not modify the entity constructor if the error lives solely inside a projection that does not use that constructor.

## 12. Step-by-step diagnostic workflow

### Step 1: Pin down a reproducible case

Identify the exact ID or condition selecting the failing record. Keep the minimal relevant data shape and the repository operation being executed.

If only some records fail, compare a readable record with an unreadable record.

### Step 2: Inspect the raw representation

Check field/column names, presence, and actual data types. Do not inspect only JSON transformed by a DTO mapper.

Data that looks like a number on screen might be a `String`, a native numeric type, or a document holding a number. Each selects a different conversion.

### Step 3: Identify creator and access strategy

Find the selected constructor/factory, parameter names, argument types, and the module's population strategy.

Distinguish failing to select a creator from the creator being called and rejecting the data.

### Step 4: Check nullability at every position

Do not check annotations alone. Cross-check primitives/wrappers, constructor invariants, getters, and legacy data schemas.

### Step 5: Check conversion

Verify source type, target type, registered converters, and conversion direction. Confirm whether the converter is actually invoked on the active read path.

### Step 6: Pinpoint the final failing layer

If the entity instantiates cleanly, inspect mappers, projections, and serializers. Do not blame every post-query exception on the persistence constructor.

### Step 7: Pick a contract-preserving fix

You may adjust code, mapping, or data. The choice must explain how both legacy and new data will be read/written consistently.

### Step 8: Verify with both representative and boundary data

Do not retry only the single fixed record. Include missing, `null`, valid, invalid, and legacy-version representations if supported.

## 13. Choose among fixing mapping, read compatibility, and migration

| Cause | Appropriate handling direction |
| --- | --- |
| Wrong alias | Fix mapping metadata to match the agreed schema/field |
| Ambiguous creator | Select creator explicitly via module mechanism |
| Missing parameter metadata | Fix how required metadata is supplied |
| `null` is a valid state | Use a model capable of representing that state |
| `null` violates business rules | Fix data or reject with clear diagnostics |
| Legacy representation follows deterministic rules | Compatibility converter or controlled migration |
| Legacy representation has ambiguous meaning | Classify and process data according to policy |
| Projection type/alias mismatch | Fix projection contract |
| Immutable object lacks update path | Use appropriate copy/wither/constructor mechanism |

A reader accepting both old and new formats can support a transition period. Writers should use one clearly defined canonical format if that is the chosen policy.

Evaluate compatibility when multiple application versions run concurrently: can the older version read data produced by the new writer? Do not test only the "new code reads old data" direction.

Migrations also need completeness and idempotency checks as required. Never silently coerce every unparseable value to `0` or `null`.

## 14. Testing from unit logic up to the real repository

### Converter unit tests

~~~java
@Test
void readsCanonicalDecimal() {
    CreditLimitReadConverter reader = new CreditLimitReadConverter();

    CreditLimit limit = reader.convert("1234.50");

    assertThat(limit.amount())
            .isEqualByComparingTo("1234.50");
}

@Test
void rejectsUnsupportedLegacyNumberFormat() {
    CreditLimitReadConverter reader = new CreditLimitReadConverter();

    assertThatThrownBy(() -> reader.convert("1.234,50"))
            .isInstanceOf(NumberFormatException.class);
}
~~~

This illustrates JUnit Jupiter and AssertJ. The second test proves current policy rejects that format; if the product must support it, update both the policy and the test.

### Mapping test from raw data

With a properly configured Mongo converter bean:

~~~java
org.bson.Document raw = new org.bson.Document("_id", "customer-42")
        .append("display_name", "Nguyen An")
        .append("birth_year", null)
        .append("credit_limit", "1234.50");

CustomerProfile profile =
        mongoConverter.read(CustomerProfile.class, raw);

assertThat(profile.getDisplayName()).isEqualTo("Nguyen An");
assertThat(profile.getBirthYear()).isNull();
assertThat(profile.getCreditLimit().amount())
        .isEqualByComparingTo("1234.50");
~~~

This test exercises the supplied converter/mapping configuration, yet does not yet prove the real repository, driver, and store use the same configuration.

Do not construct a standalone converter with different configuration and treat the result as evidence for the production bean.

### Integration test with data inserted in storage representation

A stronger verification for historical data is:

~~~text
Insert raw document/row via fixture.
Read through the real repository.
Verify the object and its invariants.
Write back if that is part of the use case.
Read raw representation to verify the writer.
~~~

Creating a new domain object and saving it can bypass the exact legacy data shape causing the bug. Raw fixtures prevent the current writer from normalizing values before the test reads them.

With JPA, manage the persistence context when testing the real read path. With MongoDB or other modules, use that module's mechanism rather than copying JPA's flush/clear mechanically.

## 15. Data matrix to verify

| Case | What to prove |
| --- | --- |
| Complete fields and canonical types | Normal read/write path works |
| Missing optional field | Model represents absent state |
| Optional field set to `null` | `null` is not coerced into a wrong business value |
| Missing required field | Fails clearly or migrates per policy |
| Empty string | Distinguished from missing/`null` |
| Legacy source type differs from current | Compatibility converter or explicit rejection |
| Value exceeding precision/range | No silent data loss |
| Constructor with invariants | Invariants enforced on materialization |
| Getter with logic | No unexpected late failure |
| Projection with `null` field | Accessor and return type fit |
| Enum with historical values | Compatibility policy verified |
| Timestamp in alternate format | Timezone/precision handled intentionally |

A test asserting only that the object is non-null is usually insufficient. Verify meaningful fields and representations prone to mismatch.

A mock repository returning a manually instantiated object does not verify constructor binding, mapping, or conversion from raw data.

## 16. Fixes that tend to hide the cause

- Adding a no-arg constructor without understanding why the current creator failed.
- Adding setters to every final field without establishing an immutability model.
- Changing every primitive to a wrapper without checking business rules.
- Assigning `0`, empty string, or the current date to missing data.
- Catching all mapping errors and returning `Optional.empty`.
- Skipping failing converters and falling back to default values.
- Removing constructor validation to accept meaningless data.
- Testing only newly created records while ignoring historical data.
- Editing serializers when the error happened before entity creation.
- Assuming converter annotations guarantee every read/write path registered them.

Such changes can make the exception vanish while leaving corrupted data or losing information. The goal is to restore the right contract, not merely keep execution moving.

## 17. Practice exercises

1. Build a raw record with `null` `birthYear` and compare `int` vs. `Integer` models.
2. Create a constructor with a `displayName` invariant and identify the failure when the field is missing.
3. Map `display_name` to `displayName` and verify constructor binding.
4. Register the `CreditLimit` converter and test both a `String` source type and another source type.
5. Compare format `1234.50` with legacy format `1.234,50` and choose a handling policy.
6. Read a real entity, then invoke a projection/getter to distinguish materialization errors from consumption errors.
7. Inspect both the raw representation after writing and the domain object after reading.
8. Write a diagnostic summary stating the record, field, data type, creator/converter, and fix direction.

Effective mapping diagnosis connects raw data to object initialization and consumption contracts. Constructors, accessors, nullability, and converters must align with actual data and the capabilities of the store module in use.
