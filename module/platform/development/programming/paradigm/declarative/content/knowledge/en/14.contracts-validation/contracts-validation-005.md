# Nested Validation and Composing Constraint Groups

A business object rarely stands alone. An order has a customer, a shipping address, and a list of line items; each line item in turn references a product and a quantity. When validating an order, the system must verify both order-level data and child objects. In addition, it may need to run different groups of rules in stages, or combine multiple small conditions into one constraint with business meaning.

In declarative programming, we describe the conditions to satisfy and let the validation engine traverse the object structure, apply rules, and collect violations. Two key mechanisms are:

- **Nested validation (cascaded validation):** from one object, continuing to validate marked child objects.
- **Constraint composition:** creating a larger constraint out of multiple smaller constraints.

Validation groups and group sequences determine which set of conditions applies and the order across stages. These mechanisms are related but do not replace each other. Understanding the boundaries clearly keeps data contracts clean, prevents missed validations, and avoids creating implicit, hard-to-predict check orders.

## 1. From One Object to the Entire Object Graph

Suppose an ordering system has the model:

~~~text
Order
├── orderNumber
├── customer
│   ├── name
│   └── email
├── shippingAddress
│   ├── street
│   ├── city
│   └── postalCode
└── items
    ├── LineItem
    │   ├── productCode
    │   └── quantity
    └── LineItem
        ├── productCode
        └── quantity
~~~

If only the direct fields of `Order` are checked, errors inside `Customer`, `ShippingAddress`, or `LineItem` can slip through. The system needs a way to traverse the object graph and apply rules at each node.

In Jakarta Bean Validation, a constraint can be placed on a field, getter, parameter, or class. The **@Valid** annotation marks a relationship requiring cascade validation. When the validator checks the parent object, it continues checking marked child objects under the active groups.

Example:

~~~java
public class Order {
    @NotBlank
    private String orderNumber;

    @NotNull
    @Valid
    private Customer customer;

    @NotNull
    @Valid
    private Address shippingAddress;

    @NotEmpty
    private List<@NotNull @Valid LineItem> items;
}
~~~

When calling the validator on `Order`, the engine can check `orderNumber`, `customer`, `shippingAddress`, the `items` list, and each `LineItem` in the list. Constraints declared on child classes are also applied when cascading to those classes.

### `@Valid` Does Not Mean `@NotNull`

The two annotations serve different roles:

- **@Valid** requests cascading into the referenced value if an object exists to check.
- **@NotNull** requires the value itself not to be null.

If `shippingAddress` is `null`, `@Valid` does not automatically report an error that the address is missing. To make the address required, add `@NotNull`. If the address exists, `@Valid` causes the validator to dive into the fields of `Address`.

Example:

~~~java
@NotNull
@Valid
private Address shippingAddress;
~~~

This can be read as two conditions: there must be an address object, and when there is an object, the constraints inside it must also be valid.

## 2. Cascade Validation Across Properties, Collections, and Containers

An object graph does not consist solely of single reference properties. It may contain lists, sets, maps, or containers like `Optional`.

Example:

~~~java
public class Order {
    @NotEmpty
    private List<@NotNull @Valid LineItem> items;

    private Map<
        @NotBlank String,
        @NotNull @Valid Address
    > deliveryPoints;
}
~~~

With container element constraints, rules can apply directly to elements:

- `@NotEmpty` on `items` checks that the list has elements.
- `@NotNull` on each element prevents null elements.
- `@Valid` on each `LineItem` continues cascading into that object.
- `@NotBlank` on map keys checks delivery point names.
- `@Valid` on `Address` values continues checking address fields.

This expresses the contract more accurately than checking only that the collection exists. A non-empty list can still contain null elements or a `LineItem` with an invalid `quantity`.

### Checking the Container and Checking Elements Are Two Layers

| Position | Example Constraint | Meaning |
|---|---|---|
| Collection | `@NotNull` | Collection must exist |
| Collection | `@NotEmpty` | Collection must have at least one element |
| Element | `@NotNull` | Each element must be non-null |
| Element | `@Valid` | Continue checking constraints inside the element object |
| Map key | `@NotBlank` | Key must have content |
| Map value | `@Valid` | Check object in value |

If the requirement is "there must be at least one line item and every line item must be valid", express both the collection condition and the element conditions.

### Containers Supporting Validation

Jakarta Bean Validation supports container element constraints through value extractors for standardized container types and extended types with corresponding extractors. When using custom containers, register an appropriate `ValueExtractor` so the engine knows how to extract elements to check.

Do not assume every custom wrapper or container type is automatically traversed. Verify that the data type has a corresponding value extractor in the provider being used.

## 3. Field-Level Constraints and Class-Level Constraints

Field constraints typically check a single value:

~~~java
public class LineItem {
    @NotBlank
    private String productCode;

    @Min(1)
    @Max(100)
    private int quantity;
}
~~~

These rules do not need to know about other fields. However, some conditions depend on multiple properties:

- start date must not be after end date;
- date of birth must match the document type;
- total quantity must not exceed the order limit;
- at least one of phone number or email must be provided.

This is a **class-level constraint** or cross-field validation. The constraint is placed on the class; the validator receives the entire object and evaluates relationships among fields.

Example:

~~~java
@ValidDateRange
public class Booking {
    private LocalDate startDate;
    private LocalDate endDate;
}
~~~

The validator can be implemented as:

~~~java
public class ValidDateRangeValidator
        implements ConstraintValidator<ValidDateRange, Booking> {

    @Override
    public boolean isValid(
            Booking booking,
            ConstraintValidatorContext context) {
        if (booking == null
                || booking.getStartDate() == null
                || booking.getEndDate() == null) {
            return true;
        }

        return !booking.getStartDate()
                .isAfter(booking.getEndDate());
    }
}
~~~

This example treats `null` as another constraint's responsibility. If business logic requires both dates to have values, place `@NotNull` on each field. Separating constraints gives each rule one clear meaning and makes it reusable.

If an error needs to be attached to a specific field, the validator can customize `ConstraintValidatorContext` to create the corresponding property node. If the error truly belongs to the relationship across multiple fields, keeping the violation at the object level helps the client understand it is a cross-field error.

## 4. Validation Groups: Selecting the Set of Constraints to Run

Not every rule needs to run in every situation. A form may be checked when saving a draft and checked more strictly upon formal submission. An API may have one rule group for creation and another for updates.

Jakarta Bean Validation allows declaring groups using marker interfaces:

~~~java
public interface DraftChecks {}
public interface SubmitChecks {}
~~~

Constraints without explicit `groups` belong to the **Default** group by default. Constraints specifying `groups` run when the corresponding group is requested.

Example:

~~~java
public class Application {
    @NotBlank
    private String applicantName;

    @Email(groups = SubmitChecks.class)
    private String email;

    @NotNull(groups = SubmitChecks.class)
    private LocalDate acceptedTermsAt;
}
~~~

When validating against `Default`, the engine checks `applicantName`. When validating against `SubmitChecks`, the engine checks `email` and `acceptedTermsAt`. If both sets must run, pass both groups or define an appropriate group sequence.

### Groups Are Not `if` Statements in Code

A group is declarative metadata indicating which check set a constraint belongs to. The application selects groups when calling the validator; the engine locates and runs matching constraints.

Do not use groups to replace all business logic. If a rule must always hold regardless of operation, keep it in `Default` or a baseline contract that is always called. If only one operation has a distinct condition, a group can express that difference.

### Example Stage-Based Groups

| Stage | Group | Example Conditions |
|---|---|---|
| Save draft | `DraftChecks` | Name entered, structurally valid data |
| Submit application | `SubmitChecks` | Valid email, terms accepted, complete address |
| Approve | `ApprovalChecks` | Verification code present, approval criteria met |

Group names should reflect business intent or usage stage. If groups are created arbitrarily per endpoint, the validation model can become hard to understand and hard to reuse.

## 5. Group Sequence: Controlling Order Between Stages

Passing multiple groups directly does not mean the engine must run them in a deterministic order. If you need a rule like "only run advanced checks after basic checks have no errors", define a group sequence.

Example:

~~~java
public interface BasicChecks {}
public interface ConsistencyChecks {}
public interface ExternalReferenceChecks {}

@GroupSequence({
    BasicChecks.class,
    ConsistencyChecks.class,
    ExternalReferenceChecks.class
})
public interface CompleteChecks {}
~~~

When calling:

~~~java
validator.validate(application, CompleteChecks.class);
~~~

the validator runs `BasicChecks` first. If this group has violations, subsequent groups in the sequence do not run. If there are no violations, the engine proceeds to `ConsistencyChecks` and then `ExternalReferenceChecks`. If a group in the sequence fails, groups after it are skipped.

### Group Sequence Does Not Order Constraints Within the Same Group

A sequence only controls order between groups. Do not rely on the execution order of two constraints in the same group to create dependencies.

For example, if one validator requires a field to have already been normalized by another validator, that is a flawed design. Validation should inspect data, not silently mutate data so a subsequent validator depends on the result.

### Sequences Differ from Direct Group Lists

~~~java
validator.validate(application,
    BasicChecks.class,
    ConsistencyChecks.class);
~~~

This call requests both groups, but does not express ordered short-circuiting like `CompleteChecks`. If ordering and stopping on stage errors are needed, pass a group sequence.

### Redefining the `Default` Group Sequence on a Class

A class can redefine the sequence for the `Default` group by placing `@GroupSequence` on the class itself. When doing so, the sequence must include that class to represent its `Default` group.

Illustrative example:

~~~java
@GroupSequence({
    Registration.class,
    AdvancedRegistrationChecks.class
})
public class Registration {
    @NotBlank
    private String name;
}
~~~

This is a specialized mechanism and requires reading the Jakarta Bean Validation rules carefully. Do not place an arbitrary sequence on a class and omit the class from the list; redefining `Default` has specific rules, and an invalid sequence causes a validation configuration error.

## 6. Constraint Composition: Multiple Conditions Forming One Rule

A constraint can be defined by combining other constraints on the same element. This is constraint composition.

For example, a confirmation code needs to be:

- non-null;
- uppercase letters and digits only;
- 8 to 12 characters long.

You can create a custom annotation:

~~~java
@NotNull
@Pattern(regexp = "[A-Z0-9]+")
@Size(min = 8, max = 12)
@Constraint(validatedBy = {})
@Target({
    ElementType.FIELD,
    ElementType.METHOD,
    ElementType.PARAMETER,
    ElementType.ANNOTATION_TYPE
})
@Retention(RetentionPolicy.RUNTIME)
public @interface ValidReferenceCode {
    String message() default "Reference code is invalid";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
~~~

By default, composing constraints are combined with logical AND: all component conditions must be valid. The `@ValidReferenceCode` annotation creates a domain-named contract instead of repeating three annotations across many places.

### Composition Is Not Cascade

The two mechanisms solve two different problems:

| Mechanism | Scope | How It Works |
|---|---|---|
| Constraint composition | Same element or object marked by the constraint | Combines multiple smaller conditions into one constraint |
| Cascade validation | Referenced object or elements inside a container | Traverses into the object graph and runs child object constraints |
| Validation group | Selected set of constraints | Runs only constraints belonging to the requested group |
| Group sequence | Order between groups | Runs sequentially and stops subsequent groups if the current group fails |

A single class can use all four mechanisms together: constraint composition on fields, `@Valid` on child objects, groups on constraints, and a sequence at the `validate` call.

### Reporting a Single Composite Violation

By default, when a composing constraint fails, the validator may report the individual component violations. If you want the API to report only one error at the composite constraint level, use **@ReportAsSingleViolation** on the composed annotation.

Example:

~~~java
@NotNull
@Pattern(regexp = "[A-Z0-9]+")
@Size(min = 8, max = 12)
@ReportAsSingleViolation
@Constraint(validatedBy = {})
@Target({
    ElementType.FIELD,
    ElementType.PARAMETER,
    ElementType.ANNOTATION_TYPE
})
@Retention(RetentionPolicy.RUNTIME)
public @interface ValidReferenceCode {
    String message() default "Reference code is invalid";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
~~~

Then, the user receives the single composite message of `ValidReferenceCode` instead of individual sub-constraint details. Choose reporting style according to need:

- Detailed reporting helps users know which specific condition failed.
- Single composite reporting keeps the API concise and avoids exposing internal rules.

### OR and Full Negation: Pay Attention to Portability

Standard Jakarta Bean Validation composition defaults to AND. Some providers, such as Hibernate Validator, provide extensions like **@ConstraintComposition** with `OR` or `ALL_FALSE` to change the combination operator.

Conceptual OR example:

~~~java
@ConstraintComposition(CompositionType.OR)
@Email
@Pattern(regexp = "^[A-Z0-9-]+$")
@Constraint(validatedBy = {})
@Target({
    ElementType.FIELD,
    ElementType.PARAMETER,
    ElementType.ANNOTATION_TYPE
})
@Retention(RetentionPolicy.RUNTIME)
public @interface EmailOrReference {
    String message() default "Value must be an email or a reference";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
~~~

This example uses a provider extension, not a portable annotation built into every Jakarta Bean Validation implementation. If the application must run across multiple providers, verify the extension used or write a custom `ConstraintValidator` expressing OR explicitly. Format constraints like `@Email` and `@Pattern` typically treat `null` as valid; if the value is required, place `@NotNull` separately where the composition is used.

Example using composition on a required field:

~~~java
@NotNull
@EmailOrReference
private String contact;
~~~

## 7. Custom Validators for Complex Composed Rules

When a condition relates multiple fields, needs service calls, or needs custom error explanations, a custom validator is usually more suitable than nesting many annotations.

For example, a profile must have at least one contact method:

~~~java
@AtLeastOneContact
public class ContactDetails {
    private String email;
    private String phone;
}
~~~

Validator:

~~~java
public class AtLeastOneContactValidator
        implements ConstraintValidator<AtLeastOneContact, ContactDetails> {

    @Override
    public boolean isValid(
            ContactDetails value,
            ConstraintValidatorContext context) {
        if (value == null) {
            return true;
        }

        boolean hasEmail = value.getEmail() != null
                && !value.getEmail().isBlank();
        boolean hasPhone = value.getPhone() != null
                && !value.getPhone().isBlank();

        return hasEmail || hasPhone;
    }
}
~~~

`@Email` and `@Pattern` constraints can continue checking the individual formats of `email` and `phone`. The class-level validator only checks the relationship "at least one field has a value".

Do not call external services or perform uncontrolled I/O inside a validator. Validation may run multiple times, across multiple threads, or in different phases. If external reference data checks are needed, clearly define cost, timeouts, caching, and unavailability handling; sometimes that check belongs in the service/domain layer rather than Bean Validation.

## 8. Group Conversion When Cascading to Child Objects

A parent object and a child object may use different groups. For example, an API validates `Order` under `SubmitChecks`, while `Address` organizes constraints under `AddressSubmissionChecks`.

Jakarta Bean Validation supports **@ConvertGroup** at the cascade point to map a group from parent to child.

Example:

~~~java
public interface SubmitChecks {}
public interface AddressSubmissionChecks {}

public class Order {
    @NotNull(groups = SubmitChecks.class)
    private String orderNumber;

    @Valid
    @ConvertGroup(
        from = SubmitChecks.class,
        to = AddressSubmissionChecks.class
    )
    private Address shippingAddress;
}

public class Address {
    @NotBlank(groups = AddressSubmissionChecks.class)
    private String street;

    @NotBlank(groups = AddressSubmissionChecks.class)
    private String city;
}
~~~

When validating `Order` under `SubmitChecks`, constraints on `orderNumber` run in group `SubmitChecks`. When cascading through `shippingAddress`, group `SubmitChecks` is converted to `AddressSubmissionChecks` for the child object.

Group conversion is only meaningful at a cascade point and requires `@Valid`. It does not change groups for constraints placed directly on the parent object.

### Why Is Conversion Needed?

- A child object may be reused across multiple contexts.
- Each context may require a different level of checking.
- Avoid forcing the child class to know the group names of every parent class.
- Keep the child object's validation contract more independent.

Conversion must be designed carefully so a parent group does not accidentally trigger too few or too many constraints on the child.

## 9. Combining Cascade, Groups, and Sequences in One Object Graph

Consider an order-submission flow:

1. Check basic order data.
2. Check consistency across line items.
3. Check address and shipping details.

We can declare:

~~~java
public interface BasicChecks {}
public interface ConsistencyChecks {}
public interface ShippingChecks {}

@GroupSequence({
    BasicChecks.class,
    ConsistencyChecks.class,
    ShippingChecks.class
})
public interface SubmitOrderChecks {}
~~~

Order:

~~~java
public interface AddressChecks {}

@ValidOrderTotals(groups = ConsistencyChecks.class)
public class Order {
    @NotBlank(groups = BasicChecks.class)
    private String orderNumber;

    @NotEmpty(groups = BasicChecks.class)
    private List<@NotNull @Valid LineItem> items;

    @NotNull(groups = BasicChecks.class)
    @Valid
    @ConvertGroup(
        from = ShippingChecks.class,
        to = AddressChecks.class
    )
    private Address shippingAddress;
}
~~~

The class-level constraint is placed directly on the class so the validator receives the entire `Order` and checks cross-field relationships. `LineItem` constraints must belong to `BasicChecks` if they are meant to run in the first stage when cascading from `Order` under that group. Example:

~~~java
public class LineItem {
    @NotBlank(groups = BasicChecks.class)
    private String productCode;

    @Min(value = 1, groups = BasicChecks.class)
    private int quantity;
}
~~~

~~~java
public class Address {
    @NotBlank(groups = AddressChecks.class)
    private String street;

    @NotBlank(groups = AddressChecks.class)
    private String city;
}
~~~

When running `SubmitOrderChecks`, the engine:

- Runs `BasicChecks` on `Order` and cascades under the corresponding group where present.
- If there are no errors, runs `ConsistencyChecks`.
- If there are no errors, runs `ShippingChecks`; on the `shippingAddress` relationship, the group converts to `AddressChecks`.

For `AddressChecks` to take effect, the `Address` class must declare constraints belonging to that group and the relationship must be marked `@Valid`. Without `@Valid`, group conversion does not automatically trigger cascading.

Constraints belonging to `Default` are not automatically added to this sequence. If they need to be checked, include `Default.class` in the sequence or design an appropriate group conversion/specific group; do not assume every cascade automatically runs both `Default` and the current group.

An important design point: a group sequence only controls order between stages. It does not itself create parent-child traversal; `@Valid` does that.

## 10. Cross-Field and Cross-Object Constraints

Some rules do not fit neatly within a single field or single object:

- Order total must equal the sum of `LineItem` amounts.
- Estimated delivery date must be after order date.
- Shipping address must be within the store's service area.
- A product may only be ordered if sufficient stock remains.

We can classify:

| Type | Scope | Example |
|---|---|---|
| Field constraint | One field | `quantity >= 1` |
| Class-level constraint | Multiple fields in one object | `startDate <= endDate` |
| Cascaded constraint | Child object | `Address.city` non-empty |
| Aggregate/domain invariant | Multiple objects or external data | Order total matches line items and inventory |

Jakarta Bean Validation fits structural validation and many rules within an object graph. However, invariants needing database queries, checking continuously changing stock, or coordinating multiple aggregates usually belong in the domain/service layer. A validation result at time T does not guarantee the condition still holds at write time T+1.

For example, an inventory check when receiving the request may succeed, yet another transaction consumes the stock before the order commits. Guaranteeing the invariant requires transactions, locking, optimistic concurrency, or an appropriate reservation mechanism. Validation annotations do not replace transactional consistency.

## 11. Check Order, Fail-Fast, and Collecting Multiple Errors

There are two common needs:

- Detecting the first error to stop early.
- Collecting all helpful errors so the user can fix them in one pass.

Group sequences solve ordering between stages. Fail-fast is a provider mode for stopping when the first violation is detected. The two mechanisms are not the same.

| Mechanism | Control Scope | Behavior |
|---|---|---|
| Multiple groups in `validate` | Set of constraints to run | Does not guarantee order between groups |
| Group sequence | Order of groups | Stops subsequent groups if the current group has errors |
| Fail-fast mode | Number of violations reported in one `validate` call | Stops upon detecting the first violation per provider |
| Default validation | Constraints in `Default` group | Runs the default set |

Fail-fast is usually a provider configuration feature and may not be portable across implementations. If an API needs to return all errors for form correction, do not enable fail-fast inadvertently.

Even without fail-fast enabled, the order of violations within the same group should generally not be treated as a stable contract. Clients should process the error list by property path and error code, without depending on return order.

## 12. Designing Error Messages for Object Graphs

With nested validation, error paths pinpoint the exact invalid data:

~~~text
shippingAddress.postalCode
items[1].quantity
deliveryPoints[warehouse].city
~~~

An API can normalize violations into a structure:

~~~json
{
  "code": "VALIDATION_FAILED",
  "violations": [
    {
      "path": "items[1].quantity",
      "constraint": "Min",
      "message": "Quantity must be at least 1"
    },
    {
      "path": "shippingAddress.city",
      "constraint": "NotBlank",
      "message": "City is required"
    }
  ]
}
~~~

Information should suffice for the client to bind errors to corresponding fields. Do not return stack traces, sensitive data, or validator implementation details.

For constraint composition with `@ReportAsSingleViolation`, the path can point to the annotated field and the composite constraint code. For class-level constraints, the path can stay at the object level or be customized to a property node if the error maps clearly to a specific field.

## 13. Common Design Mistakes

### Placing Only `@Valid` and Forgetting `@NotNull`

A null child object has no content to cascade into. If the relationship is required, add a constraint requiring a non-null value.

### Checking a Collection While Ignoring Elements

`@NotEmpty` only confirms the collection has elements. It does not confirm each element is non-null or valid. Container element constraints and cascading are needed.

### Confusing Composition with Groups

Composition combines multiple constraints into one constraint. Groups select which set of constraints to run. A composite constraint can still belong to one or more groups.

### Confusing Group Sequence with Annotation Order

Field or annotation declaration order is not a validation orchestration mechanism. Use a group sequence when ordering between stages is needed.

### Using Validators to Mutate Data

Validators should check and report violations. Normalization or transformation belongs in mappers, constructors, domain methods, or dedicated processing pipelines. If a validator both mutates and checks, results become order-dependent and hard to reproduce.

### Putting Every Rule into Bean Validation

Conditions depending on transactions, external state, or expensive queries may belong in service/domain logic. Validation annotations are not a replacement for all system invariants.

### Using Extensions While Forgetting Portability

OR composition and certain advanced features may be provider extensions. If the application switches providers, behavior may disappear. Document dependencies or use a portable custom validator.

### Creating Too Many Groups

Creating groups per endpoint or screen can make the model hard to maintain. Only create groups when genuinely distinct rule sets exist; keep core invariants in a group that always runs.

## 14. Testing Nested Validation and Constraint Composition

Tests should verify object-graph traversal, selected group sets, and constraint composition operators.

### Basic Test Matrix

| Case | Data | Expected Result |
|---|---|---|
| Valid child object | `Address` has all fields | Cascade produces no violations |
| Null child object, required relationship | `shippingAddress = null` | `@NotNull` reports error |
| Null child object, optional relationship | `optionalAddress = null` | No cascade error if no required constraint |
| Empty collection | `items = []` | `@NotEmpty` reports error |
| Null element | `items` contains `null` | `@NotNull` on element reports error |
| Invalid element field | `LineItem.quantity = 0` | `LineItem` constraint reports error |
| Basic group fails | Missing `orderNumber` | Sequence stops before later groups |
| Basic group passes | Baseline data valid | Sequence proceeds to consistency checks |
| Group conversion | Parent uses `SubmitChecks`, child gets `AddressChecks` | Child constraints in the target group run |
| Composition AND | One component fails | Composite constraint fails |
| Report single violation | Composition with `@ReportAsSingleViolation` | Result displays composite error as configured |
| Cross-field | `startDate` after `endDate` | Class-level constraint reports error |

### Testing Error Paths

Do not assert only the number of violations. Verify:

- Property paths point to the exact field or element.
- Collection indices match the invalid element.
- Expected groups and constraints actually ran.
- Error messages do not expose sensitive data.
- API mapping preserves stable error codes.

### Testing with a Real Provider

If using extensions like OR composition or fail-fast, write integration tests running against the actual provider and corresponding configuration. Unit tests for custom validators are not enough to confirm annotation metadata, group conversion, or cascading work properly.

Check as well:

- Jakarta Bean Validation API version.
- Installed provider.
- Value extractors for custom containers.
- Fail-fast configuration if used.
- How the framework integrates validation at controller, service, or persistence boundaries.

## 15. Process for Designing Validation for an Aggregate

When building validation for a multi-layered model, you can follow this sequence:

1. Draw the object graph and identify required vs. optional relationships.
2. Place simple constraints on corresponding fields.
3. Use `@NotNull` or equivalent constraints for required relationships.
4. Use `@Valid` on relationships requiring cascading.
5. For collections, check the container, each element, and each element's object graph.
6. Place cross-field constraints at the class level.
7. Separate check sets with genuinely different purposes using groups.
8. Use group sequences if short-circuiting stages are needed.
9. Use group conversion when child objects have their own group contracts.
10. Use composition to reuse groups of conditions sharing one meaning.
11. Move transaction- or external-system-dependent invariants to the domain/service layer.
12. Test violations, error paths, groups, and provider behavior.

Overview diagram:

~~~text
Validate Order
      |
      v
Order constraints
      |
      +------ @Valid ------> Customer constraints
      |
      +------ @Valid ------> Address constraints
      |                         |
      |                         +--> Group conversion (if declared)
      |
      +------ @Valid ------> List<LineItem>
                                |
                                +--> Element constraints
                                |
                                +--> LineItem constraints
      |
      v
Collect violations / apply group sequence rules
      |
      v
Validation result
~~~

## Conclusion

Nested validation extends checking from a single object to an entire object graph through cascading, typically triggered via `@Valid`. Constraint composition combines multiple small conditions into one named rule; standard Jakarta Bean Validation composition defaults to AND, while OR/ALL_FALSE may depend on provider extensions. Validation groups select rule sets, group sequences control ordering across stages, and group conversions map groups when cascading into child objects. Distinguish these mechanisms clearly, combine field constraints with class-level invariants, check both collections and elements, and keep transaction-dependent rules in the right layer. That way, data contracts can be structurally described, reused, and tested consistently.
