# Data Classes, Default Constructors, and Missing Parameter Values

## 1. A Default Value Can Belong to Different Layers

In the **Kotlin and Coroutines** chapter of the **SPRING_DATA_COMMONS** module, Kotlin data classes help describe entities and query results with a concise primary constructor. However, it is important to clarify who instantiates the object and what values are actually passed to the constructor.

For example:

~~~kotlin
data class Customer(
    val id: String,
    val displayName: String = "Unnamed"
)
~~~

The value `"Unnamed"` is a Kotlin default argument. By itself, it is not:

- A database default constraint.
- An update operation on existing records.
- A rule that replaces every empty string with the default name.
- A fix for every data conversion error.
- A guarantee that every persistence provider invokes the constructor the same way.

When reading data with Spring Data, the module's object mapping must select a constructor or creator, retrieve values from the data source, and instantiate the object. The combination of Kotlin metadata and mapper capabilities determines whether default arguments are applied.

## 2. Kotlin Applies Default Arguments When Parameters Are Omitted

With the class above, standard calls behave as follows:

~~~kotlin
val first = Customer(id = "c-1")
val second = Customer(id = "c-2", displayName = "An")
val third = Customer(id = "c-3", displayName = "")

check(first.displayName == "Unnamed")
check(second.displayName == "An")
check(third.displayName == "")
~~~

In the first call, `displayName` is omitted, so Kotlin uses the default expression. The second and third calls pass explicit values, so Kotlin keeps the passed values.

An empty string is not a missing argument. If business rules forbid empty names, validate that separately.

### 2.1. Passing Null Is Not the Same as Omitting an Argument

With a non-nullable type:

~~~kotlin
data class Customer(
    val id: String,
    val displayName: String = "Unnamed"
)
~~~

The following direct Kotlin call is type-invalid:

~~~kotlin
// Does not compile: displayName has type String, not String?.
Customer(id = "c-1", displayName = null)
~~~

If the parameter is nullable, null becomes a valid value but still does not mean omitting the parameter:

~~~kotlin
data class Message(
    val text: String? = "Default content"
)

val omitted = Message()
val explicitNull = Message(text = null)

check(omitted.text == "Default content")
check(explicitNull.text == null)
~~~

These are the rules for normal Kotlin calls. How a mapper translates missing or null data into constructor calls must be examined further; the two layers should not be conflated.

### 2.2. Default Expressions Are Evaluated When Needed

A default such as `Instant.now()` or `UUID.randomUUID()` is an executable expression, not a fixed constant stored in the schema.

If a mapper must apply that default when reading a missing field, each materialization may receive a new value. Therefore, dynamic defaults should be used intentionally, especially for IDs, creation timestamps, and historical data.

## 3. "Default Constructor" Is a Potentially Confusing Term

Three concepts should be kept separate:

| Concept | Example | Meaning |
| --- | --- | --- |
| Primary constructor with default arguments | `data class Label(val text: String = "New")` | Certain parameters can be omitted in calls via Kotlin mechanisms |
| No-argument constructor | `constructor()` | A constructor whose signature takes no parameters |
| Database-level default value | `DEFAULT 'DRAFT'` | A rule at the data store when a write operation meets default-application conditions |

A constructor with some default parameters is not necessarily a no-argument constructor. If any required parameter remains, the caller must still supply it.

### 3.1. Data Classes Do Not Require an Empty Constructor for Object Mapping

For example:

~~~kotlin
data class Customer(
    val id: String,
    val displayName: String = "Unnamed"
)
~~~

Here, `id` is required. You cannot call `Customer()` in Kotlin without supplying an ID.

Spring Data mappers that support Kotlin can instantiate objects via the primary constructor using data supplied by the store. You do not need to add an empty constructor just to eliminate all required parameters.

### 3.2. When Every Parameter Has a Default

~~~kotlin
data class DraftLabel(
    val text: String = "New",
    val visible: Boolean = false
)

val label = DraftLabel()
~~~

On the JVM, when a primary constructor has defaults for every parameter, Kotlin may also generate a no-argument constructor. That does not mean every mapper will prefer the empty constructor over the primary constructor.

Kotlin's synthetic constructor mechanisms, `@JvmOverloads`, or the no-arg plugin serve specific interoperability and instantiation purposes. They are not substitutes for identifying the exact creator used by the persistence stack.

## 4. Spring Data Selects a Creator Before Applying Parameters

In Spring Data object mapping, entity instantiation follows these general steps:

~~~mermaid
flowchart LR
    A["Document or row"] --> B["Source value conversion"]
    B --> C["Creator chosen by mapper"]
    C --> D["Parameter binding and Kotlin metadata"]
    D --> E["Instance"]
    E --> F["Population of remaining properties if any"]
~~~

For simple data classes, the primary constructor is the key instantiation point in Spring Data's Kotlin-aware mapping. For models with multiple creation paths, understand the creator selection rules of the mapper in use.

Spring Data provides the `@PersistenceCreator` annotation to designate the appropriate creator where supported:

~~~kotlin
import org.springframework.data.annotation.PersistenceCreator

data class Customer @PersistenceCreator constructor(
    val id: String,
    val displayName: String = "Unnamed"
)
~~~

The annotation is usually unnecessary for a simple data class with a clear primary constructor. Nor does it turn a creator incompatible with the data into a valid one.

Do not add numerous auxiliary constructors just to mask mapping errors. The selected constructor should have parameters and rules that make sense for the persisted data.

### 4.1. Kotlin Metadata Is Part of the Runtime Contract

The mapper must be able to recognize constructor structure, parameter names, nullability, and default arguments according to the capabilities of the stack in use.

A model that compiles does not prove all metadata and Kotlin support components are available at runtime. When module configuration or application packaging changes, verify the actual materialization path rather than only testing direct constructor calls in unit tests.

### 4.2. Do Not Create or Call Synthetic Constructors Yourself

The Kotlin compiler uses synthetic mechanisms to represent default arguments on the JVM. Applications should not rely on parameter bitmasks or synthetic constructors as a persistence API.

Declare models clearly and use the module's public mapping mechanisms. Compiler implementation details are not the application's data contract.

## 5. Missing and Null Values in Kotlin-Aware Object Mapping

An important point in Spring Data is that Kotlin-aware mappers can recognize parameters with defaults. When the data source provides no value or returns null, the binding mechanism can omit that parameter so Kotlin applies the default.

Thus, along this mapping path, null source data can result in the default argument, even though a direct Kotlin call with a nullable parameter and null does not do so.

This is behavior of the binding process, not a universal rule that "Kotlin always replaces null with default." Verify the actual mapper, converters, and module, especially when custom conversions or custom creators are involved.

### 5.1. Matrix to Understand

| Parameter Declaration | Direct Kotlin Call Omitting Argument | Kotlin-Aware Mapper Receiving Missing/Null |
| --- | --- | --- |
| `val name: String` | Invalid due to missing required parameter | No default to use; cannot fabricate a valid String from null via null-safety alone |
| `val name: String = "New"` | Uses `"New"` | Can apply default via optional parameter binding |
| `val note: String?` | Argument must still be passed in direct calls | Can receive null if the mapping path supplies null |
| `val note: String? = null` | Uses null | Null result does not distinguish missing from stored null |
| `val note: String? = "New"` | Uses `"New"` | Do not assume source null is preserved as-is; optional binding may pick the default |

A nullable parameter without a default is still a required parameter in direct Kotlin call syntax. Nullability concerns the value domain, whereas defaults concern omitting arguments.

### 5.2. Valid Values Are Not "Missing"

The following values should be preserved from source data under valid mapping:

- `0` for an integer.
- `false` for a boolean.
- Empty string `""`.
- An empty collection.

Do not use truthy/falsy checks or "empty-looking values" to convert everything to a default. That is a separate business rule and must be written explicitly if genuinely desired.

### 5.3. Defaults Do Not Handle Every Conversion Error

If the store contains an unparseable string for a numeric field, a conversion error can occur before the constructor is invoked.

For example, `sortOrder: Int = 0` is not a promise that a source value `"not-a-number"` becomes 0. Special conversion behavior requires dedicated converters and error rules.

## 6. Document Mapping Example with a Kotlin Data Class

The following example illustrates a model for Spring Data MongoDB. The snippets assume an application with appropriate mapping and repository configuration; they are not a complete connection setup.

~~~kotlin
import org.springframework.data.annotation.Id
import org.springframework.data.mongodb.core.mapping.Document

@Document("catalog_item")
data class CatalogItem(
    @field:Id val id: String? = null,
    val name: String,
    val displayLabel: String = "Unlabeled",
    val sortOrder: Int = 0,
    val active: Boolean = false,
    val note: String? = null
)
~~~

`name` is a required parameter. Other fields have explicit defaults for illustration. Having `id = null` also helps represent a new object not yet assigned an ID; it is not a reason to skip ID checks on persisted data.

### 6.1. Legacy Document Missing New Fields

~~~json
{
  "_id": "item-1",
  "name": "Notebook"
}
~~~

When materialized via a mapper supporting the defaults above, the object can receive:

~~~text
id           = item-1
name         = Notebook
displayLabel = Unlabeled
sortOrder    = 0
active       = false
note         = null
~~~

Defaults help the model read certain legacy data during schema evolution. However, they do not retroactively write those fields into the original document.

### 6.2. Document with Explicit Null

~~~json
{
  "_id": "item-2",
  "name": "Pencil",
  "displayLabel": null
}
~~~

With supported constructor defaulting, a null `displayLabel` can result in `"Unlabeled"`. If business logic needs to distinguish "field absent" from "field cleared to null," this model does not preserve that distinction after materialization.

### 6.3. Document with Concrete Values

~~~json
{
  "_id": "item-3",
  "name": "Paper pad",
  "displayLabel": "",
  "sortOrder": 0,
  "active": false
}
~~~

An empty string, 0, and false are supplied values, not cases where defaults apply due to missing parameters.

### 6.4. Document Missing Required Data

~~~json
{
  "_id": "item-4"
}
~~~

`name` is non-nullable and has no default. In the normal mapping path, this model cannot be materialized as declared; an instantiation error wrapped by the framework can occur.

Do not solve this by changing `name` to nullable or inserting a fake name if the name is genuinely required business data. Determine legacy data handling, schema rules, and appropriate conversion policies instead.

## 7. Read-Time Defaults Are Neither Migration Nor Database Defaults

The following three mechanisms have different effects:

| Mechanism | When It Takes Effect | Fixes Legacy Data Merely by Reading? |
| --- | --- | --- |
| Constructor default argument | When the creator call omits the corresponding parameter | No |
| Database default | When a write operation meets the store's application conditions | Does not backfill existing records automatically |
| Migration/backfill | When executing a designed data transformation operation | Possibly, within the operation's scope |

For example, a SQL column having a default does not mean every insert of a null value turns into the default. Inspect the write statement, null constraints, and specific database behavior.

Similarly, a constructor using `"DRAFT"` does not mean the database has a matching default constraint.

### 7.1. Queries Run Before Object Mapping

If a document does not store `displayLabel`, a query searching for fields equal to `"Unlabeled"` does not inspect the model's Kotlin default to decide whether that document matches.

The typical processing flow is:

~~~text
Store applies filter/sort/limit
    → returns source data
    → mapper creates Kotlin object
~~~

Therefore, documents with the same `displayLabel` after reading may not share the same persisted data shape.

This affects derived queries, Query by Example, counts, and projections. Do not use values observed on the mapped object as proof that every record in the store contains that field.

### 7.2. Sorting Also Relies on Source Data

A mapper may represent a missing `sortOrder` as 0. However, the store already sorted the data before the mapper applied defaults.

If the backend has special ordering rules for missing or null fields, that order will not automatically match every row actually storing 0.

If filtering and sorting must match the new model's semantics, you may need a backfill, a query expressing explicit fallback logic, or a suitable schema migration strategy.

## 8. Data Classes Do Not Guarantee Complete Immutability

Using `val` in the primary constructor is convenient for constructor binding, but `val` only prevents reassigning the property via standard Kotlin APIs.

An object referenced by a property can still be mutable. A `List` viewed through Kotlin's interface also does not guarantee nothing mutates the underlying collection.

For example:

~~~kotlin
data class Basket(
    val id: String,
    val tags: MutableList<String> = mutableListOf()
)

val first = Basket(id = "b-1")
val second = first.copy()

second.tags.add("gift")
check("gift" in first.tags)
~~~

`copy()` makes a shallow copy: both objects in the example still reference the same collection. This is a Kotlin model characteristic, not a repository bug.

If business rules require immutability, control data structures and copying rather than merely changing `var` to `val`.

### 8.1. Properties in the Class Body Are a Separate Category

~~~kotlin
data class Label(
    val id: String,
    val text: String = "New"
) {
    var selected: Boolean = false
}
~~~

`selected` has a property initializer, not a primary constructor default argument. It is also excluded from data-class-generated methods in the same way primary constructor properties are handled.

The mapper may still populate properties after instantiation depending on the model and module. Do not assume every property with `= ...` goes through the same constructor-defaulting mechanism.

## 9. copy Does Not Reapply Constructor Defaults

Omitted parameters in `copy()` take their values from the source instance. They do not automatically revert to the primary constructor's initial default expressions.

~~~kotlin
data class Message(
    val text: String? = "Default content"
)

val original = Message(text = null)
val copied = original.copy()

check(copied.text == null)
~~~

To change a field, pass the desired value:

~~~kotlin
val changed = original.copy(text = "New content")
~~~

In persistence models, `copy()` can also carry over IDs, versions, and other fields of the old object. It does not automatically create a new entity in the business sense or according to the module's new-entity detection strategy.

If a repository returns an instance after saving, the application should understand and use that result per the module's contract, especially when IDs or versions are populated. Do not assume every save mutates the immutable input instance in place.

## 10. Projections Missing Fields Can Be Masked by Defaults

Suppose a query selects only ID and name, yet the application maps the result into the full `CatalogItem`.

If the mapper allows it and applies defaults for missing fields, the resulting object may look like:

~~~text
active = false
sortOrder = 0
note = null
~~~

Those values may be fallbacks because the query omitted the fields, not actual data from the full record.

Danger arises when code treats this object as a complete entity and passes it to a replacement write operation. Depending on the store and write API, unread fields can be overwritten with fallback values.

### 10.1. Use a Result Type Matching the Query

A clearer DTO:

~~~kotlin
data class CatalogItemSummary(
    val id: String,
    val name: String
)
~~~

This DTO makes no claim to know `active`, `note`, or `sortOrder`. It makes the boundary between read-projected data and full entity state easy to verify.

Projections do not need to be designed as entities with all defaults just to keep a query from failing. The result shape should reflect the fields the query actually supplies.

### 10.2. A Default ID Does Not Make a Partial Entity Valid for Writes

If a query omits the ID and the model has `id: String? = null`, the object may lack the identifier needed for update operations.

Do not generate a random ID during reads to mask this case. Choose the right projection, fetch the ID when needed, or keep partial read data out of entity write paths.

## 11. Defaults Can Collapse the Three States of a Partial Update

A patch API often needs to distinguish:

1. Client omits the field: keep the current value.
2. Client sends null: clear the value if permitted.
3. Client sends a concrete value: replace the value.

If you only use `note: String? = null`, the first two cases can both become null after binding. Using another default can still lose source information in a different way.

Changes can be modeled explicitly:

~~~kotlin
sealed interface NoteChange {
    object Keep : NoteChange
    data class Set(val value: String?) : NoteChange
}

data class UpdateNote(
    val note: NoteChange = NoteChange.Keep
)

fun applyNote(
    current: CatalogItem,
    command: UpdateNote
): CatalogItem = when (val change = command.note) {
    NoteChange.Keep -> current
    is NoteChange.Set -> current.copy(note = change.value)
}
~~~

Here:

- `Keep` means unchanged.
- `Set(null)` means set to null.
- `Set("Note")` means set new content.

The request-handling layer must convert source input into this model properly. The snippet does not configure JSON deserialization by itself and does not imply an arbitrary persistence mapper automatically creates three-state semantics for the application.

API command models and entity models can have different requirements. Do not reuse the same data class solely because field names match.

## 12. Dynamic Defaults Must Be Restricted to Creation Time

Consider the model:

~~~kotlin
data class Entry(
    val id: String,
    val createdAt: Instant = Instant.now()
)
~~~

`Instant` in the example belongs to `java.time`. If a read path applies the default when `createdAt` is absent, the result is the materialization time, not evidence of when the record was created.

Two reads of the same missing data can produce two different values. This distorts auditing interpretation and can mask incomplete historical data.

Consider business-appropriate alternatives:

- Generate the timestamp explicitly in the creation flow using a controlled time source.
- Use auditing capabilities supported by the module if it is application-managed metadata.
- Represent unknown historical data with an appropriate type/contract.
- Backfill according to a well-founded rule if legacy data needs normalization.

Do not fabricate historical timestamps just to satisfy a non-nullable type.

Similarly, a default granting elevated privileges, fake balances, or completed business states can make missing data look valid. Defaults must make sense when applied to source data, not merely make the constructor run.

## 13. Kotlin Null-Safety Does Not Replace Data Validation

`String` and `String?` describe value domains in Kotlin. They do not automatically create:

- `NOT NULL` constraints in every database.
- Non-empty string checks.
- Length or format validation.
- Foreign keys or business-value checks.

For example, `name: String` still allows `""` or whitespace-only strings without dedicated validation.

A model can enforce conditions in `init`:

~~~kotlin
data class ValidatedName(
    val value: String
) {
    init {
        require(value.isNotBlank()) {
            "Name must not be blank"
        }
    }
}
~~~

If the persistence creator goes through that check, invalid legacy data can also cause materialization to fail. That may be desirable, but it must be evaluated when changing schemas or model rules.

Do not scatter fallbacks everywhere to hide broken data. Distinguish a new field with a valid default from a violated invariant.

## 14. Coroutines Change How Results Are Awaited, Not Constructor Rules

A coroutine repository can return a data class as follows in a supporting module:

~~~kotlin
import kotlinx.coroutines.flow.Flow
import org.springframework.data.repository.kotlin.CoroutineCrudRepository

interface CatalogItemRepository :
    CoroutineCrudRepository<CatalogItem, String> {

    fun findByActiveTrue(): Flow<CatalogItem>
}
~~~

This example requires a suitable module and coroutine repository infrastructure; merely declaring the interface does not make every store support coroutines.

When looking up an item:

~~~kotlin
suspend fun requireItem(
    repository: CatalogItemRepository,
    id: String
): CatalogItem = repository.findById(id)
    ?: throw NoSuchElementException("Catalog item not found")
~~~

Distinguish between:

| Result | Meaning |
| --- | --- |
| Repository returns null for a matching single result | No record found per query contract |
| Data found but creator cannot receive a valid `name` | Materialization error, not "not found" |
| An optional field uses a default | Instance created according to mapper binding rules |
| Coroutine cancelled or I/O error | A different control/error signal, not a missing field |

Do not use an overly broad catch that converts all errors into null. Doing so can turn invalid data, connection errors, or cancellation into a false "no record" outcome.

With `Flow`, materialization errors may surface during collection rather than when receiving the Flow object. `suspend` and `Flow` cannot repair missing data or add defaults beyond existing mapper rules.

## 15. Comparing Capabilities Across Persistence Stacks

| Stack or Module | Points to Determine |
| --- | --- |
| Kotlin-aware Spring Data object mapping | Selected creator, optional binding, nullability, and conversion |
| Spring Data MongoDB | How missing document fields, null fields, projections, and converters affect the constructor |
| Spring Data JDBC/R2DBC | Rows/columns actually returned by queries, module mapping, and full queries vs. projections |
| Spring Data JPA | Entities materialized by the JPA provider; do not assume Commons' constructor mapping path applies identically |
| Other modules or custom converters | Whether they go through the Kotlin defaulting mechanism under consideration or replace instantiation |

With JPA, constructor requirements, proxies, and how providers populate state are a separate topic. Kotlin plugins for JPA can help satisfy those requirements, but they are not a promise that a null column automatically becomes a primary constructor default argument.

With row mapping, an unselected column does not necessarily reach the creator the same way a selected column with SQL NULL does. Modules or custom mappers may handle or reject it earlier. Do not generalize document-mapping behavior as a rule for every driver.

## 16. Evolving Schemas with Defaults Needs a Clear Plan

Suppose `displayLabel` is added to a model with existing legacy data. An implementation plan might include:

1. Determine whether the default applies accurately to legacy data or only to newly created records.
2. Allow reading legacy data under the chosen contract.
3. Update write paths to persist the new field when needed.
4. Decide whether to backfill, especially if queries/sorts depend on that field.
5. Once data is normalized, re-evaluate fallbacks and invariants.

Default constructors can be part of a compatibility plan, but they do not replace the full plan.

In particular, if fallbacks mask a projection missing fields, guard against code assuming backfill is complete just because every in-memory object has a value.

## 17. Scenarios to Verify

The scenarios below are test-design criteria, not reports of executed code or confirmation of a specific module configuration:

| Scenario | What to Observe |
| --- | --- |
| Call Kotlin constructor omitting optional argument | Default is used per language rules |
| Call constructor with nullable argument set to null | Null is preserved in direct calls |
| Source missing optional field | Actual mapper/module defaulting behavior |
| Source contains null for a field with a default | Confirm whether null becomes the default or follows a separate path |
| Source missing required field without default | Error is not masked by fake data |
| Source contains 0, false, or empty string | Not treated as a missing parameter |
| Source has wrong type | Conversion fails or runs designed converter |
| Query projection omits some fields | DTO and write paths do not mistake fallbacks for full state |
| Save and re-read immutable entity | Store-populated IDs, versions, and values are used properly |
| Field has dynamic time or ID default | No fake history/identifiers generated on read |
| Using Flow or suspend repositories | Mapping errors distinguished from not-found and cancellation |
| Switching from Commons mapper to JPA provider | Re-verify constructor and null/default semantics |

A unit test calling only `CatalogItem(name = "Notebook")` proves Kotlin default arguments, not that the mapper handles documents or rows with missing fields as intended.

To verify persistence, use actual source data and the real module or an equivalent materialization step. When evaluating null vs. missing, create two separate test cases if the store can distinguish them.

## 18. Knowledge Self-Check

1. Why does `String?` not mean "can omit the parameter" in all Kotlin calls?
2. With `text: String? = "New"`, how does a direct call passing null differ from a mapper choosing to omit the parameter?
3. Why can a data class with a required parameter still be instantiated by Spring Data via its primary constructor?
4. Does a field defaulting to 0 on an object prove the database stores 0?
5. Why might queries and sorts not reflect fallbacks just applied by the mapper?
6. Why is `copy()` not a way to restore initial constructor defaults or create a complete new entity?
7. When does a dynamic default like `Instant.now()` distort interpretation of historical data?
8. Why should constructor errors in coroutines not be converted into "not found" results?

The key takeaway when using data classes with Spring Data is to describe value domains and instantiation paths accurately: default arguments belong to the constructor, missing/null data is interpreted by the mapper, and store constraints and defaults belong to a separate layer. Being able to read legacy data only makes sense when those layers align with the application's business contracts and queries.