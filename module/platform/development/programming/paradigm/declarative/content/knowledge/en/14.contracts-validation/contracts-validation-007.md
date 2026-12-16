# Validation Groups and Selecting Condition Sets by Use Case

In **Declarative Programming**, a data contract describes the conditions that a value or object must satisfy. The validation engine evaluates those conditions and returns the result, rather than having every place in the application rewrite checking statements. However, an object may go through many different use cases: creating, updating, submitting for review, publishing, importing data, or transitioning state. Each use case may require a different set of conditions.

**Validation groups** are Jakarta Bean Validation's mechanism for grouping constraints into named sets. When calling the validator, the application selects one or more groups suitable for the current operation. As a result, the same data model can be validated against different contracts without running every condition in every situation.

For example, an article might require:

- On creation: no ID may be supplied, and title and body must have values.
- On update: an ID must be present to identify the article; basic conditions still apply.
- On publish: in addition to basic conditions, the article must be approved and have a valid publication time.

~~~mermaid
flowchart TD
    A[Article command] --> B{Use case}
    B -->|Create| C[OnCreate]
    B -->|Update| D[OnUpdate]
    B -->|Publish| E[PublishChecks]
    C --> F[Validation engine]
    D --> F
    E --> F
    F --> G[Result: violations or valid]
~~~

Validation groups only select **the set of constraints to evaluate**. They do not perform creation, updating, or publishing operations themselves; nor do they replace access-control checks, database state checks, or business processing.

## 1. Constraints and Groups in Jakarta Bean Validation

Jakarta Bean Validation defines a standard API for declaring and executing constraints on beans, properties, method parameters, return values, and collection elements. Common implementations include Hibernate Validator. New applications use the `jakarta.validation` package; legacy applications may use `javax.validation`. These two namespaces belong to different API generations and should not have their annotations and providers mixed.

A constraint is typically declared with an annotation:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public class UserInput {
    @NotBlank
    @Size(max = 80)
    private String displayName;
}
~~~

When `groups` is omitted, the constraint belongs to the default group `Default`. Thus, the call:

~~~java
validator.validate(input);
~~~

is equivalent to validating against `Default`.

A constraint can be assigned to one or more groups:

~~~java
@NotNull(groups = OnUpdate.class)
private Long id;
~~~

This constraint is evaluated only when `OnUpdate` is selected, or when a selected group inherits the group containing that constraint.

### Commonly Used Constraints

| Constraint | Condition | Note on Null |
|---|---|---|
| `@NotNull` | Value must not be null | Use when null is invalid |
| `@NotEmpty` | Non-null and non-empty per supported type | Valid for string/list/map with at least one element |
| `@NotBlank` | Non-null string with at least one non-whitespace character | Applies only to `CharSequence` |
| `@Size` | Length/size within bounds | Usually treats null as valid |
| `@Pattern` | String matches regex | Null is usually valid |
| `@Positive` | Number greater than 0 | Null is usually valid |
| `@Past`, `@Future` | Instant before/after present | Null is usually valid |

Many constraints check content without automatically requiring a non-null value. For example, if a field is both required and limited to 80 characters, you usually need to combine `@NotBlank` and `@Size(max = 80)`. Do not assume `@Size` or `@Pattern` rejects `null` automatically.

## 2. Naming Groups After Use Cases

Groups are typically declared as empty marker interfaces. Group names should reflect the **reason for validation** or the operation being performed:

The example below illustrates naming. If a use case must also run `Default` constraints, the corresponding group can extend `Default` as shown in the next section.

~~~java
public interface OnCreate {}
public interface OnUpdate {}
public interface OnPublish {}
public interface OnImport {}
~~~

A constraint can belong to multiple groups:

~~~java
@NotBlank(groups = {OnCreate.class, OnUpdate.class})
private String title;
~~~

However, if a condition applies to most use cases, placing it in `Default` is usually cleaner. Then use-case groups only add their specific conditions.

| Use Case | Common Conditions |
|---|---|
| Create | Does not accept server-generated ID; required fields must be present |
| Update | Has ID or version to identify the record; checks editable data |
| Patch | Checks only sent fields, then checks object invariants after merge |
| Publish | Complete content, approved status, valid publication time |
| Import | Source format, reference codes, and import-specific conditions |

Do not create groups for every minor variation if constraints do not genuinely differ. Too many groups make contracts hard to understand and turn group selection into complex configuration.

## 3. The Default Group and Group Inheritance

Every constraint without explicit `groups` belongs to `jakarta.validation.groups.Default`. If a group interface extends `Default`, validating that group also applies constraints belonging to `Default`.

Example:

~~~java
import jakarta.validation.groups.Default;

public interface OnCreate extends Default {}
public interface OnUpdate extends Default {}
~~~

Constraint declarations:

~~~java
public class ArticleCommand {
    @NotBlank
    private String title;

    @Null(groups = OnCreate.class)
    @NotNull(groups = OnUpdate.class)
    private Long id;
}
~~~

When calling:

~~~java
validator.validate(command, OnCreate.class);
~~~

the validator evaluates constraints in `Default` together with constraints in `OnCreate`. Because `OnCreate` extends `Default`, `title` is still checked, while `id` must be null on creation.

Similarly:

~~~java
validator.validate(command, OnUpdate.class);
~~~

This call evaluates `Default` and `OnUpdate` constraints, so `title` remains required and `id` must be non-null.

If a group does not extend `Default`, selecting that group **does not automatically run** default constraints. In that case, you can pass multiple groups simultaneously:

~~~java
validator.validate(command, Default.class, OnPublish.class);
~~~

Or define a group sequence if check ordering is needed. Choose one consistent approach so basic constraints are not accidentally skipped.

### Group Inheritance Differs from Group Sequence

These two mechanisms address two different needs:

- **Group inheritance:** a child group includes the parent group's constraints. This is a membership relationship and does not specify execution order.
- **Group sequence:** specifies evaluation order across groups; if an earlier group has violations, subsequent groups in the sequence do not run.

Do not use group inheritance to assume validation ordering. When order matters, use `@GroupSequence`.

## 4. Example: Same `Article` for Create, Update, and Publish

We define the groups:

~~~java
import jakarta.validation.groups.Default;

public interface OnCreate extends Default {}
public interface OnUpdate extends Default {}
public interface OnPublish {}
~~~

Input model:

~~~java
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Null;
import jakarta.validation.constraints.Size;
import java.time.Instant;

public class ArticleCommand {
    @Null(groups = OnCreate.class)
    @NotNull(groups = OnUpdate.class)
    private Long id;

    @NotBlank
    @Size(max = 120)
    private String title;

    @NotBlank
    private String body;

    @NotNull(groups = OnPublish.class)
    private Instant publicationTime;

    @AssertTrue(groups = OnPublish.class)
    public boolean isReadyToPublish() {
        return statusApproved && body != null && !body.isBlank();
    }

    private boolean statusApproved;

    // Getters/setters omitted to focus on validation.
}
~~~

Meaningful conditions:

- `title` and `body` belong to `Default`, so they apply to both create and update since those two groups extend `Default`.
- `id` must be null in `OnCreate`, but non-null in `OnUpdate`.
- `publicationTime` and `isReadyToPublish` are evaluated only when `OnPublish` is selected.

Group selection at processing points:

~~~java
Set<ConstraintViolation<ArticleCommand>> createErrors =
    validator.validate(command, OnCreate.class);

Set<ConstraintViolation<ArticleCommand>> updateErrors =
    validator.validate(command, OnUpdate.class);

Set<ConstraintViolation<ArticleCommand>> publishErrors =
    validator.validate(command, Default.class, OnPublish.class);
~~~

This is an illustrative example. In a real application, approved status should be retrieved from an authoritative data source, rather than trusting a Boolean sent by the client. Validation groups are not a data-protection or authorization mechanism.

## 5. Selecting Groups at the Use-Case Boundary

A maintainable principle is letting the controller or application service select the group based on the identified operation. Do not let clients send arbitrary group names in the payload for the server to execute directly, as clients could bypass conditions required by the server.

Example with a service:

~~~java
public Article create(ArticleCommand command) {
    validate(command, OnCreate.class);
    return articleRepository.create(command);
}

public Article update(ArticleCommand command) {
    validate(command, OnUpdate.class);
    return articleRepository.update(command);
}

private void validate(
    ArticleCommand command,
    Class<?> group
) {
    Set<ConstraintViolation<ArticleCommand>> violations =
        validator.validate(command, group);

    if (!violations.isEmpty()) {
        throw new ConstraintViolationException(violations);
    }
}
~~~

The snippet is shortened to show group selection; a general implementation may accept `Class<?>... groups` and normalize errors according to the API contract.

### With Spring

In Spring applications integrating Bean Validation, `@Validated` can specify groups at the request entry point:

~~~java
@PostMapping("/articles")
public Article create(
    @RequestBody @Validated(OnCreate.class) ArticleCommand command
) {
    return articleService.create(command);
}
~~~

`@Valid` is typically used to trigger validation and cascading under the default group; Spring's `@Validated` supports declaring groups at certain integration points. Specific activation behavior depends on the Spring version, annotation placement, and method validation configuration. When explicit control across multiple use cases is needed, `Validator` can be called directly in the application service.

### Method Validation

Jakarta Bean Validation also provides `ExecutableValidator` to check parameters and return values of methods/constructors. Groups can also be passed when validating method parameters or return values. This is useful when the contract sits at the service method API rather than only on DTOs. Frameworks may provide automatic integration, but ensure proxies/interceptors are actually enabled.

## 6. Group Sequence: Ordered Checking and Early Stopping

There are situations where checks must run in order. For example:

1. Check basic data.
2. Only when basic data is valid, run more expensive or business-state-dependent checks.

`@GroupSequence` defines that order:

~~~java
import jakarta.validation.GroupSequence;
import jakarta.validation.groups.Default;

@GroupSequence({
    Default.class,
    OnPublish.class
})
public interface PublishChecks {}
~~~

When validating:

~~~java
Set<ConstraintViolation<ArticleCommand>> errors =
    validator.validate(command, PublishChecks.class);
~~~

The validator evaluates `Default` first. If there is at least one violation in this group, `OnPublish` is not evaluated. Only if the first group has no errors does the validator run `OnPublish` constraints.

Group sequences help:

- Avoid running later checks when basic data is already invalid.
- Make ordering explicit in the validation contract.
- Reduce expensive operations if implemented in custom validators.

However, do not use sequences merely hoping constraints report errors in a prettier order. Early stopping means users may have to fix earlier-step errors before seeing later-step errors. Choose based on business requirements and execution cost.

### Passing Multiple Groups Simultaneously Does Not Create a Sequence

~~~java
validator.validate(command, Default.class, OnPublish.class);
~~~

This call requests validating both groups, without specifying order between them. If you need to guarantee `Default` runs first and stops before `OnPublish` on errors, you must use a group sequence.

### Rules for Avoiding Sequence Cycles

A group sequence must not circularly reference itself through other groups or sequences. Nested sequences can be expanded per Bean Validation definitions, yet cyclic structures are invalid and can cause a `GroupDefinitionException`. Keep the sequence graph simple and test group configuration at application startup.

## 7. Redefining the `Default` Group Sequence for a Class

Besides standalone sequence interfaces, a class can redefine the sequence of its own `Default` group by placing `@GroupSequence` on the class. When doing so, the sequence must contain the class itself to represent its default constraints:

~~~java
@GroupSequence({
    Booking.class,
    BookingChecks.class
})
public class Booking {
    @NotNull
    private String customerId;

    @AssertTrue(groups = BookingChecks.class)
    private boolean capacityAvailable;
}
~~~

The additional group is declared separately:

~~~java
public interface BookingChecks {}
~~~

Here, `Booking.class` in the sequence represents the class's default constraints; `BookingChecks` is the additional group. When validating `Default` on `Booking`, the provider applies the sequence defined for the class.

This is an advanced technique. Forgetting to include the class in the sequence or mistakenly including `Default.class` in a way that creates a cycle can make the definition invalid. For multiple independent use cases, standalone sequence interfaces are usually easier to read and less surprising.

## 8. Cascade Validation and Group Conversion

One object may contain another object. The `@Valid` annotation instructs the validator to continue checking nested objects. By default, the group being validated on the parent object is propagated to child objects.

~~~java
public class CustomerCommand {
    @NotBlank
    private String name;

    @Valid
    private Address address;
}

public class Address {
    @NotBlank
    private String street;
    @NotBlank
    private String city;
}
~~~

When validating `CustomerCommand` under `Default`, the validator also checks `Address`'s `Default` constraints.

If a child object has a different contract from the parent object, `@ConvertGroup` can convert groups during cascading:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.groups.ConvertGroup;
import jakarta.validation.groups.Default;

public interface AddressChecks {}

public class Address {
    @NotBlank(groups = AddressChecks.class)
    private String street;

    @NotBlank(groups = AddressChecks.class)
    private String city;
}

public class CustomerCommand {
    @Valid
    @ConvertGroup(
        from = Default.class,
        to = AddressChecks.class
    )
    private Address address;
}
~~~

In the example, when the parent is validated under `Default`, the group passed down to `Address` is converted to `AddressChecks`. `@ConvertGroup.List` can be used when multiple mappings are needed. Group conversion only works at cascade points marked with `@Valid`; it is not a global group-switching mechanism.

Clearly specify which groups propagate down and which groups are converted. If the parent is validated with `OnCreate` while only a conversion from `Default` is declared, that mapping does not automatically convert `OnCreate`; to convert the create group, declare a matching mapping or design appropriate group inheritance.

### Cascading on Collections and Container Elements

`@Valid` can be placed on collection elements to check each child object:

~~~java
public class OrderCommand {
    @NotEmpty
    private List<@Valid OrderLine> lines;
}
~~~

Constraints placed on container elements can also specify groups:

~~~java
public class OrderCommand {
    private List<@NotBlank(groups = OnCreate.class) String> tags;
}
~~~

When using container element constraints, verify the Jakarta Bean Validation version and provider support. For nested generic types, test null collections, empty collections, and invalid elements.

## 9. Cross-Field Validation and Custom Constraints

Some rules involving multiple fields cannot be expressed via annotations on a single property. For example:

- `startDate` must be before `endDate`.
- `discount` may only be used when `couponCode` is present.
- `APPROVED` status requires `reviewerId`.

You can use a class-level constraint and assign it to the appropriate group:

~~~java
@ValidDateRange(groups = OnCreate.class)
public class BookingCommand {
    private LocalDate startDate;
    private LocalDate endDate;
}
~~~

The `@ValidDateRange` annotation must be defined with `@Constraint` and a `ConstraintValidator<ValidDateRange, BookingCommand>`. The validator reads both fields and returns valid/invalid. If the rule applies only on creation, assign `groups = OnCreate.class`; if it applies everywhere, leave the default as `Default`.

For custom constraints, you should:

- Handle `null` under a clear policy; do not let `null` cause `NullPointerException`.
- Return violations with helpful property paths and message templates.
- Avoid side effects such as database writes or external requests.
- Avoid querying the database per field when it can be checked more consistently in an application/domain service.
- Keep validators thread-safe; providers may reuse validator instances.

Validation is a contract-checking step. Rules depending on the latest database state, user permissions, or concurrent contention usually need to be re-verified in the service/transaction, because validation results can become stale before writing data.

## 10. Selecting Groups by Operation Type

### Create

When creating, certain server-generated fields must be absent or not client-controlled. Using `@Null(groups = OnCreate.class)` for the ID field is an example. Required fields and basic formats can belong to `Default`, with `OnCreate` extending `Default`.

### Update

For full updates, ID or version may be required to identify the resource and control optimistic locking. However, validation groups do not automatically verify that the resource exists; the service must still query and check version at write time.

### Patch

`PATCH` usually means updating only the sent fields. A `PATCH` DTO needs to preserve presence information to distinguish absent, `null`, empty, and explicit values. Do not mechanically apply all constraints of a create DTO to a `PATCH` payload, because a partial payload may omit required fields of the complete resource.

A common approach:

1. Validate types and syntax of fields actually present in the patch.
2. Apply the patch to the current record according to defined semantics.
3. Validate invariants on the resulting post-merge state.
4. Inside a transaction, recheck permissions and concurrency conditions before saving.

Groups can help select constraints in steps 1 and 3, but do not replace presence tracking or `PATCH` semantics.

### Publish / Approve

A publish command often requires extra business conditions: complete content, approved status, valid timestamp. A dedicated group such as `OnPublish` clarifies these constraints and avoids applying them when the user is only saving a draft.

However, whether the user has permission to publish is authorization. Passing `OnPublish` validation must not be treated as proof that the user has permission to perform the operation.

### Import

Data imported from files may need a dedicated group to check external codes, source required fields, mapping rules, and formats. After importing, domain invariants must still be protected just as when creating data through regular APIs.

## 11. Groups Do Not Replace Domain Models or Authorization

Validation groups are a way to select constraints, not an object state model. Avoid using groups as a workflow engine:

- `OnCreate` does not mean the object is guaranteed to be created.
- `OnApprove` does not mean the caller has been granted approval rights.
- `OnDelete` does not confirm deletion is safe or completed.
- `OnPublish` does not replace checking current state and concurrency conditions.

Domain conditions must be protected in the domain model or application service. Permission conditions must be checked via authorization. Final data constraints should additionally be protected in the database where appropriate.

A request can pass Bean Validation yet fail because:

- The referenced record does not exist.
- The user lacks permission.
- The version has changed.
- Business state no longer allows the operation.
- A unique constraint is violated due to a concurrent request.

That is not a reason to stuff every rule into custom validators; place each rule in the layer that has enough information and can guarantee correctness.

## 12. Group Selection and Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Use-case group does not extend `Default` and caller forgets to pass `Default` | Basic constraints do not run | Extend `Default` or pass both groups |
| Thinking group inheritance establishes order | Constraints may run in unspecified order | Use a group sequence if short-circuiting is needed |
| Passing multiple groups and expecting the first group to run first | No order guarantee | Use `@GroupSequence` |
| Using `@Valid` without understanding group propagation | Nested constraints may not be selected as intended | Check propagated group and use `@ConvertGroup` |
| Using groups to represent permissions | Can create authorization vulnerabilities | Check permissions in the security/application layer |
| Using the same DTO for `PATCH` and create | Partial payloads get rejected or data is cleared accidentally | Track presence, validate patch, then validate post-merge state |
| Putting expensive constraints into every group | Unnecessary latency | Select appropriate groups, avoid side effects in validators |
| Letting clients choose groups | Clients can bypass mandatory contracts | Server chooses groups based on endpoint/use case |
| Forgetting to test group sequences at startup | May hit group definition errors at runtime | Test and initialize validators early |

### Null and Groups Are Two Orthogonal Axes

Groups decide **when** a constraint runs. Constraints decide **which condition** must hold. For example, `@NotNull(groups = OnUpdate.class)` means the field must not be null when checked under `OnUpdate`; it does not mean every field in `OnUpdate` is non-null.

A field may:

- Have no constraint in the selected group.
- Have `@NotNull` in the selected group.
- Have another constraint such as `@Size` that accepts `null`.
- Be checked via a custom class-level constraint.

Inspect both group membership and individual constraint semantics when interpreting results.

## 13. Testing Validation Groups

A solid test suite verifies both that constraints run and that constraints do not run in other groups.

Example with `ArticleCommand`:

~~~java
@Test
void createRejectsClientSuppliedId() {
    ArticleCommand command = validCommand();
    command.setId(10L);

    Set<ConstraintViolation<ArticleCommand>> errors =
        validator.validate(command, OnCreate.class);

    assertTrue(errors.stream()
        .anyMatch(error -> error.getPropertyPath().toString().equals("id")));
}

@Test
void updateRequiresId() {
    ArticleCommand command = validCommand();
    command.setId(null);

    Set<ConstraintViolation<ArticleCommand>> errors =
        validator.validate(command, OnUpdate.class);

    assertTrue(errors.stream()
        .anyMatch(error -> error.getPropertyPath().toString().equals("id")));
}

@Test
void draftDoesNotRequirePublicationTime() {
    ArticleCommand command = validCommand();
    command.setPublicationTime(null);

    Set<ConstraintViolation<ArticleCommand>> errors =
        validator.validate(command, OnCreate.class);

    assertTrue(errors.isEmpty());
}
~~~

This is illustrative code; add imports, factories, and fixtures fitting your project. Key tests should cover:

1. **Group isolation:** `OnCreate` constraints do not accidentally run in `OnUpdate` unless inherited.
2. **Default inclusion:** groups extending `Default` actually run basic constraints.
3. **Group sequence:** later groups do not run when an earlier group has violations.
4. **Cascade:** child objects are validated under the intended group.
5. **Group conversion:** groups convert properly at `@Valid` points.
6. **Cross-field constraints:** valid/invalid field combinations are tested.
7. **Null/empty cases:** test `null`, empty strings, whitespace, empty collections, and concrete values.
8. **Use-case boundaries:** endpoints/services select the right group for each operation.

Do not assert the order of violations inside `Set<ConstraintViolation<?>>` when no group sequence specifies ordering. Ordinary iteration order of results is not a stable contract.

## 14. Organizing Groups for Maintainability

As use cases grow, several practices help:

- Place group interfaces in a package near the DTOs or API contracts that use them.
- Use names expressing operations, e.g., `OnCreate`, `OnUpdate`, `OnPublish`.
- Keep shared constraints in `Default` when appropriate.
- Avoid creating groups solely to categorize error messages; message templates and error codes handle that.
- Avoid creating an overly broad composite group that causes endpoints to accidentally run unneeded constraints.
- Use group sequences for order, not annotation declaration order.
- Keep custom validators pure, fast, and side-effect-free.

### When Should You Use Separate DTOs?

If create, update, and publish have substantially different data structures, separate DTOs can be clearer than one large DTO with many groups:

| DTO | Contract |
|---|---|
| `CreateArticleRequest` | Fields client is allowed to send on creation |
| `UpdateArticleRequest` | ID/version and updatable fields |
| `PublishArticleRequest` | Information required to publish |

Validation groups are helpful when structures are largely similar and most constraints are shared. Separate DTOs fit better when payloads, field ownership, or update semantics differ significantly. Both techniques can be combined.

## 15. Validation Groups in the Bigger Picture of Declarative Programming

Validation groups are a way to describe sets of conditions that must hold for a context. They share common ground with other declarative models: the author specifies conditions, while the engine evaluates them. Still, each tool has a different scope and evaluation time:

| Approach | Described Conditions | Evaluation Scope |
|---|---|---|
| Bean Validation group | Bean constraints per use case | At API/service boundaries or when validating beans |
| SQL `CHECK`/`NOT NULL` | Data constraints that must hold in tables | When the database performs data operations |
| Java `if`/`else` | Concrete conditions and execution branches | Along the program's control flow |
| Logic/constraint solver | Relations and conditions among variables/values | When querying or solving problems |
| Business DSL | Rules of a specific domain | According to the DSL interpreter/compiler |

A constraint such as "capacity must be greater than 0" can be checked in Bean Validation to return friendly errors before processing, while also being protected by a `CHECK` constraint in the database to maintain integrity when data arrives from multiple applications. The two layers have different goals and complement each other.

In SQL, a `CHECK` condition evaluating to `UNKNOWN` due to `NULL` is usually not treated as `FALSE`; hence `CHECK (capacity > 0)` does not necessarily reject rows with `capacity` as `NULL`. If a column is required to have a value, add `NOT NULL`.

Validation groups are especially useful when constraint sets depend on use cases, whereas database constraints usually protect general data invariants. Do not convert every business condition into groups, or expect groups to replace durable constraints at the storage layer.

## 16. Self-Check Questions

A course management system has three operations:

- Create course: ID generated by server, title required, capacity must be greater than 0.
- Update course: ID required, title and capacity must still be valid.
- Open registration: beyond basic conditions, the course must have `startDate`, `endDate`, and `startDate` must be before `endDate`.

Design:

- Appropriate groups for create, update, and open-registration.
- Which constraints belong to `Default` and which belong only to one use case.
- A group sequence to check basic data before checking open-registration conditions.
- How to cascade validation for a nested `Schedule` object in `Course`.
- How to select groups in the controller or application service.
- Tests confirming create rejects ID, update requires ID, and open-registration checks the date range.

Then explain:

- Why calling `validate(bean, Default.class, OnPublish.class)` does not guarantee `Default` runs first?
- When is group inheritance needed, and when is a group sequence needed?
- Why does the `OnPublish` group not replace authorization?
- If a `PATCH` request sends only `capacity`, why is it necessary to preserve presence and validate state after merging?
- When should DTOs be split instead of adding more groups to one class?

Validation groups enable a data contract to be evaluated according to the exact usage context. When groups are selected at the use-case boundary, shared constraints are kept in `Default`, sequences are used only when ordering is truly required, and cascading is configured explicitly, the system can reuse rules while preserving the exact requirements of each operation. This is a declarative way to express sets of conditions to satisfy, leaving the validation engine responsible for evaluating them.
