# `save` and the Meaning of Return Type `<S extends T>`

In Spring Data, a `repository.save(entity)` call looks like a simple CRUD operation. However, its signature carries an important type-system decision:

```java
<S extends T> S save(S entity);
```

The method does not simply accept and return the repository's domain type `T`. It declares its own type parameter `S`, constrains `S` within the type hierarchy of `T`, and binds the input type to the result type. Understanding this binding helps you read the API accurately, avoid unnecessary casts, and use the right object after saving.

This lesson belongs to the **CRUD Contract** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`). We will distinguish three issues that are often conflated: **the static type of the result, the actual instance returned, and the save mechanism of each module**. Commons abstractions unify many parts of the contract, but new-entity detection, mapping, auditing, version control, and transactions still depend on the store's capabilities and configuration.

The code snippets about generics are Java type-reading examples, not a complete persistence application. At runtime, you still need a Spring Data module, a validly mapped model, compatible dependencies, and an appropriate storage environment.

## 1. Reading the Signature from the Outside In

Part of the repository contract has the shape:

```java
public interface CrudRepository<T, ID> extends Repository<T, ID> {
    <S extends T> S save(S entity);
}
```

This is an excerpt for reading the signature, not the full source code of the interface.

| Element | Scope | Meaning |
| --- | --- | --- |
| `T` | Repository type parameter | The domain type managed by the repository. |
| `ID` | Repository type parameter | The identifier type used in operations such as `findById`. |
| `<S extends T>` | Type parameter of the `save` method | Each call selects a type `S` conforming to the upper bound `T`. |
| `S entity` | Method parameter | The input must have a type compatible with `S`. |
| `S` before the name `save` | Return type | The result has the same type parameter `S` resolved for the call. |

If you declare:

```java
interface DocumentRepository extends CrudRepository<Document, Long> {
}
```

then `T` is already `Document`, and `ID` is already `Long`. The corresponding signature of the save operation can be read as:

```java
<S extends Document> S save(S entity);
```

`S` is not a field of the entity and is not directly tied to the ID. It is a Java type parameter name; the name could be different while the meaning remains the same.

### 1.1. `extends` Here Is an Upper Bound

`S extends T` allows `S` to be `T` itself or a valid subtype of `T`. Do not read it as "accepts subclasses only, not `T`."

In generic bound declarations, `extends` is also used when the bound is an interface. It does not mean every case is an inheritance relationship between two concrete classes.

### 1.2. The Type Is Chosen per Call

A repository managing `Document` can be used across multiple calls with different types `S`, provided the actual model and module allow saving them:

```text
Call 1: S = Invoice
Call 2: S = Report
Call 3: S = Document
```

This does not change the type `T` declared on the repository. The repository still manages `Document`; the method preserves the appropriate type information at each call site.

## 2. Why Not Just Write `T save(T entity)`?

Suppose we have a minimal model for reading generics:

```java
class Document {
}

class Invoice extends Document {
}

class Report extends Document {
}
```

These empty classes only illustrate type relationships. They do not yet have an identifier or mapping to run against a store.

If the method had the signature `T save(T entity)` on the `Document` repository, the return type would only be described as `Document`:

```java
// Suppose this API only declared: Document save(Document entity).
Document saved = simplifiedRepository.save(new Invoice());
```

Even when passing an `Invoice`, this contract does not preserve the `Invoice` type on the result. To assign the result to an `Invoice` variable, the caller might have to cast or redesign the API.

With `CrudRepository`'s signature:

```java
Invoice input = new Invoice();
Invoice saved = documents.save(input);
```

Java can infer `S` as `Invoice`. Because both the parameter and the result use `S`, no cast is needed to obtain the desired return type.

You can picture it as:

```text
T = Document
    └── S = Invoice
          ├── parameter: Invoice
          └── result:    Invoice
```

This is the benefit of a **generic method**. It is not evidence that the repository has changed into `CrudRepository<Invoice, Long>`.

### 2.1. `S = T` Is Still the Normal Case

If a repository directly manages one type `LearningTask`, with no class hierarchy to worry about:

```java
interface TaskRepository extends CrudRepository<LearningTask, Long> {
}

LearningTask saved = tasks.save(task);
```

At this call, `S` can be `LearningTask`, equal to `T`. You do not need to create a subclass just to "properly use" the generic signature.

### 2.2. Types Outside the `T` Family Are Still Rejected

With a repository managing `Document`, the following call is invalid by type:

```java
// Invalid: String is not part of the Document hierarchy.
documents.save("Arbitrary content");
```

`<S extends T>` enables subtype preservation; it does not turn the repository into a place to save any Java object.

## 3. Static Type Determines Which Information Is Preserved

An easy point of confusion is that Java infers from the types at the call site; it does not automatically recover any type information that was widened earlier.

```java
Invoice invoice = new Invoice();
Invoice first = documents.save(invoice);

Document widened = invoice;
Document second = documents.save(widened);
```

`widened` currently refers to an `Invoice`, but the declared type of the variable is `Document`. At the second call, the contract can be used with `S` as `Document`.

You cannot rely solely on the runtime object to write:

```java
Document widened = new Invoice();

// Invalid: the argument has type Document, which is not enough to guarantee an Invoice result.
Invoice saved = documents.save(widened);
```

The compiler will not accept an inference that every `Document` passed in is an `Invoice`.

### 3.1. `var` Does Not Recover a Widened Type

```java
Invoice invoice = new Invoice();
var first = documents.save(invoice);
// first has static type Invoice.

Document document = invoice;
var second = documents.save(document);
// second has static type Document.
```

`var` asks the compiler to infer the variable type from the expression. It does not turn that inference into a runtime class check.

### 3.2. You Can Specify the Type Argument Explicitly, but That Cannot Fix an Incompatible Input Type

Java syntax allows:

```java
Invoice saved = documents.<Invoice>save(invoice);
```

Usually you do not need to write it explicitly because the compiler can infer it. If the input only has type `Document`, specifying `<Invoice>` does not make it become an `Invoice`:

```java
Document document = new Invoice();

// Invalid: document does not have a static type compatible with parameter Invoice.
Invoice saved = documents.<Invoice>save(document);
```

The usual solution is to keep the appropriate type at the API boundary when it is genuinely needed, rather than adding casts just to hide a design that already lost type information.

### 3.3. Repository Generics Do Not Automatically Have Covariance

In Java, `CrudRepository<Invoice, Long>` is not automatically a subtype of `CrudRepository<Document, Long>` just because `Invoice` extends `Document`.

`save`'s ability to accept `Invoice` and return `Invoice` comes from the method-level type parameter `<S extends T>`. Do not use it to infer substitution rules across all parameterized repository types.

## 4. Preserving the Type Binding When Writing Intermediate Methods

A wrapper method can accidentally lose the benefit provided by the original API:

```java
static Document saveDocument(
        CrudRepository<Document, Long> repository,
        Document document) {
    return repository.save(document);
}
```

With this signature, the caller only receives `Document`, even when passing `Invoice`. The framework did not lose the type; the contract of the intermediate method widened both input and output.

If the helper's goal is to preserve subtypes within the `Document` family, you can write:

```java
static <S extends Document> S saveDocument(
        CrudRepository<Document, Long> repository,
        S document) {
    return repository.save(document);
}
```

Then:

```java
Invoice saved = saveDocument(documents, new Invoice());
```

There is no need to create such a helper just to wrap a single call. This example shows why you should preserve the type binding when there is a real reason to build an intermediate API layer.

A business service can also intentionally return a DTO instead of an entity. That is completely different from accidentally losing a type: the service is defining its own result contract according to the needs of the use case.

## 5. Return Type Does Not Mean Same Instance

Once `S` is understood, separate the question of type from the question of Java object identity.

```java
LearningTask input = new LearningTask("Learn CRUD contracts");
LearningTask saved = tasks.save(input);
```

The contract states that `saved` has a type compatible with the call. It does not let you assume:

```java
saved == input
```

is always `true`.

`==` compares whether two references point to the same Java object. One store may update the passed-in object; another store or model may return a different instance representing the post-save state.

Examples of state needed after saving may include:

- An ID assigned or processed according to the store's strategy.
- A version value when concurrency control is supported and properly enabled.
- Auditing data assigned during the appropriate save lifecycle.
- State that has passed through the module's mapping or callback mechanisms.

These possibilities depend on the model, module, and configuration. Not every `save` call automatically generates all of the values above.

### 5.1. Usage Rule: Continue with the Returned Result

Clear style:

```java
LearningTask saved = tasks.save(input);
Long id = saved.getId();
```

Style that easily depends on implementation-specific behavior:

```java
tasks.save(input);
Long id = input.getId();
```

The second approach may work in one configuration, but it should not be treated as a consequence of the Commons signature. When post-save data is needed, using the returned result keeps your code independent of whether the input instance is mutated in place.

If you need to confirm that the state was actually saved correctly, a re-read in an appropriate test context also provides different evidence from merely inspecting the returned object.

### 5.2. Immutable Models Make This Difference Easier to See

With an immutable model, the object does not necessarily have setters to change ID or version in place. The module may need to construct a new instance carrying the post-save state if it supports that kind of model.

```text
Before save: instance A, id not yet set
After save:  instance B, id assigned

The static type of both can be the same.
A and B are not required to be the same reference.
```

`<S extends T>` does not prevent returning a new instance. It requires the result to conform to the call's type `S`, not that the Java object identity remain unchanged.

## 6. JPA Illustrates Why the `save` Result Matters

Spring Data JPA typically chooses the `persist` path for an entity detected as new and the `merge` path for an entity not detected as new. That is a mechanism of the JPA module, not a mandatory internal definition for every Commons repository.

In particular, JPA `merge` copies state into a managed entity and returns a reference to that managed entity. A detached input object does not automatically become managed just by being passed into `merge`.

```java
Order detached = obtainDetachedOrder();
Order saved = orders.save(detached);
```

In that case, using `saved` means something different from continuing to assume `detached` is the instance managed by the persistence context.

An important boundary should be added: an entity being managed in a persistence context does not mean it remains managed across every transaction boundary or after the context closes. The return value of `save` does not grant a "permanently managed" status.

Within an enclosing JPA transaction, a managed entity can be synchronized via dirty checking. However, a repository in another store does not by default have an equivalent mechanism. When learning the Commons contract, keep these separate:

```text
Return type:       Java generics and method contract
Returned instance: actual result after the save operation
Persistence state: module/store mechanism and lifecycle
```

## 7. Generics Do Not Decide `INSERT`, `UPDATE`, or New Status

`S` is a Java type, not a flag indicating whether an entity already exists in the database. The same type `LearningTask` can be passed when creating a new record or saving a change.

```java
LearningTask created = tasks.save(newTask);
LearningTask updated = tasks.save(changedTask);
```

Both calls can use `S = LearningTask`, while the module handles persistence state differently.

### 7.1. New-Entity Detection Is a Separate Mechanism

A module may inspect the ID, a version property, or a mechanism such as `Persistable.isNew()` to decide the save path. The exact rules need to be understood according to the module and version in use.

Avoid the following two absolute assumptions:

```text
Non-null ID => the object definitely already exists in the database.
Null ID     => every store can automatically generate an appropriate ID.
```

A new object may have been assigned an ID by the application beforehand. Conversely, a model with an empty ID may not have a valid auto-generation strategy for the store. The `ID` type on the repository only describes the identifier data type; it does not configure the identifier generation mechanism.

If using `Persistable`, the value of `isNew()` becomes part of the model's responsibility and the save lifecycle under the supported mechanism. Do not return `true` forever just to force a single save while ignoring the consequences for subsequent saves.

### 7.2. `save` Is Not a Way to Express a Universal PATCH

A design mistake is creating an object with only an ID and one property and calling `save`, assuming all remaining properties will be preserved:

```java
// Intent: only change title.
// Risk: this object may lack state required by the save path.
LearningTask partial = createPartialTask(id, newTitle);
tasks.save(partial);
```

Commons does not define `save` as "ignore every null value and update the remaining fields." Save, merge, state replacement, and property handling behavior depend on the store and mapping.

The update path is usually clearer when you read the object, apply the permitted behavior, and save the result:

```java
LearningTask task = tasks.findById(id)
    .orElseThrow(() -> new IllegalArgumentException("Task not found"));
task.rename(newTitle);
LearningTask saved = tasks.save(task);
```

This is an illustrative orchestration snippet; `rename` needs to be implemented by the model. In a real application, transaction boundaries and concurrency control must be chosen appropriately. A read-then-save sequence by itself does not eliminate update races.

If you need a conditional update or a partial database-level update, use the corresponding capability of the module or a custom implementation, and check the impact on callbacks, versions, and auditing.

### 7.3. The Signature Does Not Define Creation or Upsert Policy

The name `save` and its return type do not tell you that every store always executes the same "insert if absent, update if present" policy. For example, one module may go through JPA's persistence mechanism, while a document module may have a different way of saving.

If business logic requires "create only when not yet present" or "update only for the current version," express and enforce that condition with the appropriate capability. Do not infer the condition from the name `save`.

An `existsById` call before `save` also does not automatically make the sequence atomic: state can change between the two accesses.

## 8. A Subtype Accepted by Java Still Needs Valid Mapping

The generics example allows:

```java
Invoice saved = documents.save(new Invoice());
```

However, compiler acceptance only confirms the Java type relationship. To save it, the module also needs to know how to handle `Invoice`:

- Is there mapping for the domain type or an appropriate hierarchy strategy?
- Are the ID and ID-generation strategy valid?
- How does the store represent the subtype's data?
- When reading back through the base-type repository, what type is constructed from the data?
- Are converters or callbacks compatible with this model?

JPA has its own inheritance mapping mechanisms. Document modules have their own ways of identifying types and constructing objects. You should not carry configuration from one side to the other just because both use `CrudRepository`.

### 8.1. Type `S` Is Not a Promise About `getClass()`

A return type conforming to `S` does not require the result to always have the exact same concrete runtime class as the input. A persistence provider may use a proxy or another object representation supported by the model.

Therefore, when checking the result, prefer properties and behavior belonging to the contract rather than asserting:

```java
saved.getClass() == input.getClass()
```

must always hold across every store and configuration.

If called with a variable of static type `Document`, `S` may be `Document`; that signature does not provide any special guarantee that the caller can cast the result to an arbitrary subtype.

## 9. A Returned Object Does Not Mean Committed

A `save` call returning normally is not enough to assert that data has been committed and made durable in every context.

Keep these points in time separate:

| Point in time | Meaning |
| --- | --- |
| `save` call returns | The caller has the operation's result according to the current contract and implementation. |
| Changes synchronized to the database | May involve flush in JPA or the write mechanism of another module. |
| Transaction finishes successfully | Changes are committed according to the transaction and store capabilities in use. |
| Re-read in another context | Verifies the observable state in that context, subject to isolation level and related configuration. |

These points may be close together or lie at different boundaries. With JPA inside an enclosing transaction, SQL execution or constraint errors can appear later than the `save` call.

Service example:

```java
@Transactional
public Order confirm(Long id) {
    Order order = orders.findById(id)
        .orElseThrow(() -> new IllegalArgumentException("Order not found"));
    order.confirm();
    return orders.save(order);
}
```

Assuming the service is invoked through an appropriate Spring transaction mechanism, transaction completion is coordinated at the proxy boundary. The `return` statement inside the method body does not make `save` an independent commit right on that line; errors can still occur when the transaction completes before the result is returned to the outer caller.

Therefore, a catch block wrapping only `save` inside the service is not guaranteed to cover every error occurring at transaction completion.

`CrudRepository` also does not declare a general promise about flushing. Methods like `saveAndFlush` belong to specialized APIs, such as the JPA module; flush still does not mean commit.

## 10. Input Errors, Conflicts, and Caller Responsibility

### 10.1. Do Not Use `null` to Represent the Absence of an Entity

The parameter to `save` must be a valid non-null entity. Do not write:

```java
// Invalid according to the input contract.
tasks.save(null);
```

If there is no object to save, handle that situation before calling the repository. `save` is not a method that accepts an `Optional` and decides on its own to skip.

The successful result of `save` is the saved object, not `Optional<S>`. Conversely, `findById` uses `Optional<T>` because looking up by identifier may yield no result.

The two signatures answer two different questions:

```java
<S extends T> S save(S entity);  // saves a provided object
Optional<T> findById(ID id);    // looks up an object that may not exist
```

### 10.2. Correct Java Type Is Not Enough to Guarantee Valid Data

An entity with a compatible type can still violate database constraints, mapping, business rules, or data-type limits.

| Situation | How to handle |
| --- | --- |
| Null argument | Validate input before the repository. |
| Missing mapping or converter | Fix the model and corresponding module configuration. |
| Unique key or other constraint violation | Clarify data rules and handle errors according to business context. |
| Version mismatch | Handle concurrency conflicts per application policy and store capability. |
| Error during flush or commit | Inspect the full transaction boundary, not just the `save` line. |

There is no single exception list covering every save path across all modules. Commons provides related contracts and exception hierarchies, while specific errors can originate from the module, driver, or persistence mechanism.

### 10.3. Optimistic Locking Requires Real Support

When a store supports optimistic locking and the model is properly configured, the version can participate in the update condition. If the state no longer matches, the operation can fail with an error such as `OptimisticLockingFailureException` or a corresponding exception in the execution path.

The fact that `S` preserves the type does not mean `save` always succeeds in the face of conflicts. Do not catch every version error and blindly retry with the same stale entity. You may need to re-read state, recompute the business decision, or report the conflict according to specific requirements.

Auditing that records who performed an action or when also does not replace optimistic locking. Historical metadata and concurrent update control have different responsibilities.

## 11. Relation to `saveAll` and Other Repository Types

`CrudRepository`'s contract extends the type-preservation idea to a collection of elements:

```java
<S extends T> Iterable<S> saveAll(Iterable<S> entities);
```

If the input is declared as a collection of `Invoice`, the result can preserve the corresponding element type:

```java
List<Invoice> input = List.of(new Invoice(), new Invoice());
Iterable<Invoice> saved = documents.saveAll(input);
```

If the input has been widened to a `Document` collection containing multiple kinds:

```java
List<Document> mixed = List.of(new Invoice(), new Report());
Iterable<Document> saved = documents.saveAll(mixed);
```

The contract does not provide a separate static type for each position in a Java collection whose declared element type is uniform.

### 11.1. Do Not Confuse `Iterable` with `List`

With `CrudRepository`, do not assign the result of `saveAll` directly to `List<S>` just because a concrete implementation might return an object implementing `List`:

```java
// Do not rely on this assumption when the contract returns Iterable<Invoice>.
// List<Invoice> saved = documents.saveAll(input);
```

`ListCrudRepository` is the variant that provides `List` on the corresponding collection operations. The container type of the result and the element type `S` are two separate concerns.

Do not fix this by casting `Iterable` to `List` and depending on implementation details. Choose the appropriate contract or explicitly convert the result into the desired collection.

### 11.2. `saveAll` Is Not Automatically an Atomic Bulk Operation

The multi-element save contract does not automatically guarantee:

- Only a single SQL statement or a single network request.
- JDBC batching is enabled.
- Every store saves the entire collection in a single transaction.
- Callbacks or auditing behave the same way as a specialized bulk API.

When you need to correlate results with inputs, do not assume the shared contract guarantees every ordering detail the application wants to rely on. Check the module's documentation or use appropriate identifiers to correlate when needed.

### 11.3. Reactive Repositories Add a Result Wrapper Layer

A corresponding reactive contract can have the shape:

```java
<S extends T> Mono<S> save(S entity);
```

The type binding `S` is still present, but the result sits inside a publisher. Receiving a `Mono` does not mean the operation has already executed and completed; you need to understand subscription and the module's reactive lifecycle.

Do not turn a blocking repository call into non-blocking access simply by wrapping the result in `Mono`. Choose a module and driver with reactive support when using a reactive contract.

## 12. Observing Properly During Practice and Testing

To test a specific save path, choose a store that can execute the model and set expectations according to the appropriate contract.

### 12.1. What Is Worth Checking?

- Take the object from the `save` result and check the post-save properties that the model actually requires.
- Re-read to verify the data was mapped properly, instead of only looking at the input instance.
- With an immutable model supported by the store, confirm the post-save data is present on the returned result.
- With versioning or auditing, enable the required configuration and test with a deterministic data source.
- With transactions, observe state after commit or rollback at the appropriate boundary.

A test that only calls `save` on a mock and compares against a stubbed return value proves nothing about the store's ID generation, mapping, or new-entity detection.

### 12.2. Avoid Mistakenly Testing the Instance Instead of Persistence

In JPA, the persistence context can hold newly created or modified entities. When the goal is to verify that state has gone through the database, design an appropriate re-read—for instance, flushing and detaching the entity from the context before reading in a properly configured test.

That still does not turn `flush` into commit. If the goal is to verify a service's transaction, do not use an enclosing test transaction that accidentally provides the boundary the service code is missing.

These techniques depend on JPA. With MongoDB, JDBC, or another store, choose verification methods suited to its mechanism instead of copying `EntityManager` operations.

### 12.3. Distinguish Four Questions in Test Results

| Question | Appropriate evidence |
| --- | --- |
| Does the compiler preserve type `Invoice`? | Signature and Java code using generics correctly. |
| What post-save data does `save` return? | Observing the module's real result with the chosen model and configuration. |
| Was the data written correctly? | Re-reading via the appropriate storage path, avoiding inspecting only in-memory state. |
| Did the use case commit or roll back properly? | Checking the transaction boundary and observable state beyond that boundary. |

Do not use evidence from the top row to draw conclusions for the remaining three rows.

## 13. Common Mistakes When Reading and Using `save`

| Misconception or code pattern | Problem | Fix |
| --- | --- | --- |
| `<S extends T>` only accepts subclasses of `T` | Ignores the case where `S` is `T` itself. | Read this as an upper bound. |
| Runtime type is `Invoice`, so every variable can get that type back | Ignores the declared static type. | Keep the appropriate type at the API boundary or accept the wider contract. |
| Call `save` and always keep using the old instance | Depends on the implementation mutating the input in place. | Use the returned object when post-save state is needed. |
| `saved == input` must always be true | Confuses return type with reference identity. | Check required data and behavior without assuming the same instance. |
| Non-null ID means the entity definitely exists | Confuses an assigned identifier with persistence state. | Understand the module and model's new-entity detection mechanism. |
| If the compiler accepts a subtype, the store can definitely save it | Confuses type checking with mapping support. | Configure and verify the store's capabilities. |
| `save` equals updating non-null fields | Assigns the API a PATCH semantics not in the common contract. | Design the update flow or use a suitable specialized operation. |
| Returning from `save` means already committed | Confuses call completion with transaction completion. | Identify transaction boundaries, flush, and commit. |
| Cast the result to fix lost type information | May hide an unsuitable intermediate contract. | Review the helper or service signature first. |
| Use raw `CrudRepository` for convenience | Weakens type checking and produces unchecked warnings. | Keep full repository type parameters. |

## 14. Contract-Reading Exercises

### Exercise 1: Inferring Type at Each Call

Suppose both `Invoice` and `Report` extend `Document`, and `documents` has type `CrudRepository<Document, Long>`:

```java
Invoice invoice = new Invoice();
Document document = invoice;

var a = documents.save(invoice);
var b = documents.save(document);
Report c = documents.save(new Report());
```

**Hint:** `a` has static type `Invoice`, `b` has static type `Document`, and `c` matches a call using `S = Report`. The fact that `document` currently refers to an `Invoice` does not change its static type.

### Exercise 2: Spotting an Instance Assumption

A snippet calls `notes.save(note)` and then returns `note.getId()` without using the result of `save`. Where is the risk?

**Hint:** The code assumes the ID was updated directly on the input. Use the returned result and check the model/store's ID-generation strategy.

### Exercise 3: Right Type, Failed Save

`Invoice saved = documents.save(invoice)` compiles successfully, but the module reports that the type is not mapped. Does this contradict `<S extends T>`?

**Hint:** No. Generics verify Java type relationships; mapping and persistence capability are separate requirements.

### Exercise 4: Is a Test Using `save` Enough?

A test saves an entity inside an open transaction and sees a non-null ID. Can you conclude the transaction committed successfully?

**Hint:** Not yet. The ID can be assigned before commit. Verify the transaction goal at the appropriate boundary and account for possible errors upon completion.

### Exercise 5: Preserving Type Through a Helper

A helper accepts and returns `Document`, but callers want to pass `Invoice` and receive a result of type `Invoice`. Where should you start fixing this?

**Hint:** Check whether the helper genuinely needs to preserve subtypes. If so, bind input and output using a method-level type parameter instead of adding casts at every call site.

When reading `save`, keep three ideas together: **`S` binds the input type to the result; the returned result is the object to use for post-save state; and save mechanisms and transaction guarantees must be understood according to the executing module**. Separating these three layers helps you use the Commons CRUD contract accurately and extend to other stores without carrying over implicit assumptions from a single implementation.
