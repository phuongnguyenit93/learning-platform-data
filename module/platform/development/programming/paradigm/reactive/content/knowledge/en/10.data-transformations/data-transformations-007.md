# Separating Valid Data and Representing Validation Errors

In the `REACTIVE_PROGRAMMING` module, we build asynchronous pipelines based on the Publisher–Subscriber contract and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operators, schedulers, error handling, and testing in the Java ecosystem. When a stream contains many input records, not every record satisfies business rules. A pipeline needs to determine which records are valid, which records are rejected, and why they were rejected so the system can continue processing good data while retaining details that need correction.

The distinction to make is that **a validation error on a record** is usually a business outcome of checking data, whereas **the `onError` signal** indicates that the subscription has failed and terminated. If `onError` is used for every invalid record, a single validation error can halt the entire stream. The appropriate approach is usually to represent validation outcomes as data, then separate valid and invalid branches using Reactor operators.

## 1. Distinguishing Validation Errors from Pipeline Errors

Suppose a system receives a stream of customer creation requests. Each request must have a properly formatted email and an age within the allowed range. There are three distinct cases:

- A record missing an email or having an invalid age: the data reached the system but violates business rules. We need to return validation errors tied to that record.
- An external checking service is unreachable or the database goes down: the pipeline cannot perform its work. This is an operational error that can be propagated via `onError`.
- A valid record: proceeds to the next step for persistence or further processing.

| Scenario | Appropriate Representation | Can the Stream Continue? |
|---|---|---|
| A field violates a rule | Invalid validation result containing a list of issues | Yes, for other records |
| A valid record | Valid validation result containing the verified value | Yes |
| Validation service fails | `onError` or an operational-error result type if business rules require per-record isolation | Not by default, unless the error is recovered |
| Unexpected programming bug | Let the error propagate clearly and handle it at an appropriate boundary | Usually terminates the subscription |

Reactive Streams defines `onError` as a terminal signal. After this signal, the subscription emits no further `onNext` or `onComplete`. Therefore, if you need to collect multiple validation errors within the same batch, treat them as part of the result data rather than turning each error into a terminal signal.

## 2. Representing Validation Results as Data

A validation result should retain the input, the accepted value if valid, and the list of issues if invalid. This representation lets downstream know which record was rejected and why.

```java
record ValidationIssue(
    String field,
    String code,
    String message
) {}

record ValidationResult<T>(
    T input,
    Optional<T> acceptedValue,
    List<ValidationIssue> issues
) {
    ValidationResult {
        acceptedValue = Objects.requireNonNull(acceptedValue);
        issues = List.copyOf(issues);
    }

    boolean isValid() {
        return issues.isEmpty();
    }

    static <T> ValidationResult<T> valid(T value) {
        return new ValidationResult<>(value, Optional.of(value), List.of());
    }

    static <T> ValidationResult<T> invalid(
            T input,
            List<ValidationIssue> issues) {
        if (issues.isEmpty()) {
            throw new IllegalArgumentException("At least one validation issue is required");
        }
        return new ValidationResult<>(input, Optional.empty(), issues);
    }
}
```

`Optional<T>` avoids using `null` to represent the absence of an accepted value. `issues` contains every error detected on the record, not just the first one. The `isValid()` method determines status based on the issue list. In real applications, you can also include a record ID, validation timestamp, rule version, or data source for traceability.

Example of a customer validator:

```java
ValidationResult<Customer> validateCustomer(Customer customer) {
    List<ValidationIssue> issues = new ArrayList<>();

    if (customer.email() == null || !customer.email().contains("@")) {
        issues.add(new ValidationIssue(
            "email", "EMAIL_INVALID", "Invalid email"
        ));
    }

    if (customer.age() < 18) {
        issues.add(new ValidationIssue(
            "age", "AGE_TOO_LOW", "Customer must be at least 18 years old"
        ));
    }

    if (!issues.isEmpty()) {
        return ValidationResult.invalid(customer, issues);
    }

    return ValidationResult.valid(customer);
}
```

The validation logic can collect multiple errors on the same record. Rules run synchronously and do not throw exceptions for invalid data. If the input violates rules, the function returns a `ValidationResult` carrying those errors.

## 3. Validating Each Element in a `Flux`

Given a `Flux<Customer>`, use `map` to turn each record into a validation result:

```java
Flux<ValidationResult<Customer>> outcomes = customers
    .map(this::validateCustomer);
```

This is a one-to-one transformation: each input element produces one `ValidationResult`. An invalid record still produces an output element because validation errors are represented as data. Consequently, an invalid record does not terminate the subscription and subsequent records continue to be validated.

If you use `filter` directly:

```java
Flux<Customer> validCustomers = customers
    .filter(this::isValid);
```

invalid records are discarded without keeping the reason. This approach is only appropriate when dropping bad data is intentional and no error reporting is needed. If auditing, returning errors to the sender, or allowing data correction is required, preserve the validation result before branching.

## 4. Separating Valid and Invalid Data

Once you have a `Flux<ValidationResult<T>>`, you can create two branches with `filter`:

```java
Flux<Customer> validCustomers = outcomes
    .filter(ValidationResult::isValid)
    .map(result -> result.acceptedValue().orElseThrow());

Flux<ValidationResult<Customer>> rejectedCustomers = outcomes
    .filter(result -> !result.isValid());
```

The valid branch emits only accepted values; the rejected branch retains both the original record and the list of issues. However, both variables reference the same `outcomes` Publisher. If `outcomes` is a cold source, subscribing independently to the two branches can cause upstream validation to run twice. For sources with side effects such as service calls or logging, this can cause divergent results or duplicate work.

When both branches must be consumed simultaneously from a single upstream execution, use `publish` with a transform function to share one subscription:

```java
record ValidationReport<T>(
    List<T> accepted,
    List<ValidationResult<T>> rejected
) {}

Mono<ValidationReport<Customer>> report = outcomes.publish(shared -> {
    Mono<List<Customer>> accepted = shared
        .filter(ValidationResult::isValid)
        .map(result -> result.acceptedValue().orElseThrow())
        .collectList();

    Mono<List<ValidationResult<Customer>>> rejected = shared
        .filter(result -> !result.isValid())
        .collectList();

    return Mono.zip(accepted, rejected)
        .map(tuple -> new ValidationReport<>(
            tuple.getT1(), tuple.getT2()
        ));
});
```

`publish`'s transform function allows multiple branches to consume a single upstream source together. `Mono.zip` waits for both branches to complete and combines the valid list and rejected list into a single report. This is useful for moderately sized batches when a single aggregated result must be returned.

`collectList()` holds all elements of a branch in memory until the source completes. Do not use this aggregation approach on an infinite stream or an overly large batch. For long streams, write each result to a data store, queue, or bounded sink instead of collecting everything into a list.

## 5. Persisting Both Branches Separately in a Single Run

In real data processing, you often need to save valid records to a primary store and rejected records to an error store so users can inspect or fix them. You can use the same source-sharing technique:

```java
Mono<Void> routeResults = outcomes.publish(shared -> Mono.when(
    shared
        .filter(ValidationResult::isValid)
        .concatMap(result -> acceptedRepository.save(
            result.acceptedValue().orElseThrow()
        ))
        .then(),

    shared
        .filter(result -> !result.isValid())
        .concatMap(rejectedRepository::save)
        .then()
));
```

Here, each branch consumes the results belonging to its group. `concatMap` performs save operations sequentially and moves to the next element only after the previous save Publisher completes. `Mono.when` waits for both branches to complete. `publish` shares one upstream subscription so validation does not run twice.

If ordering across branches has business significance, design an additional coordination step or record consistent state. The two branches are processed independently, so there is no guarantee that valid and invalid records will be persisted in their original interleaved order. If global ordering is required, you can persist validation results into an intermediate store with sequence numbers and then process sequentially.

## 6. Asynchronous Validation

Some validation rules must call external services, such as checking a customer ID, verifying an address, or checking a quota. In that case, the validation function can return `Mono<List<ValidationIssue>>` instead of returning a result immediately.

```java
Flux<ValidationResult<Customer>> outcomes = customers.flatMap(
    customer -> ruleService.validate(customer)
        .map(issues -> issues.isEmpty()
            ? ValidationResult.valid(customer)
            : ValidationResult.invalid(customer, issues)),
    32
);
```

The `32` parameter caps the number of asynchronous validations running concurrently via `flatMap`. This avoids launching too many requests at once. `flatMap` may emit results in completion order, not necessarily input order. If you need to preserve input order while still allowing bounded concurrency, consider `flatMapSequential`; if strict sequentiality is needed, use `concatMap`.

Business errors detected by rules are still returned in the `issues` list. If the validation service is unreachable or a request fails, `ruleService.validate` may emit `onError`; by default, that error terminates the pipeline. If the business requirement is to isolate operational failures per record and continue with other records, represent that state explicitly in a separate result type—such as `ValidationServiceFailure`—along with a correlation ID and retry policy. Do not catch every error and turn it into "invalid data", because an operational failure does not prove the record is invalid.

## 7. `handle` and the Limits of Filtering Data

The `handle` operator lets you emit zero or one output signal per source element inside a synchronous callback. It can be useful for conditional filtering or transformation:

```java
Flux<Customer> validCustomers = customers.handle((customer, sink) -> {
    ValidationResult<Customer> result = validateCustomer(customer);
    if (result.isValid()) {
        sink.next(result.acceptedValue().orElseThrow());
    }
});
```

This example emits only valid customers. Invalid records are dropped without emitting an error signal or retaining an issue list. If you need to separate the two groups, `handle` alone does not produce two output Publishers; emit `ValidationResult` as data first and then branch as shown above.

Do not use `onErrorContinue` as a per-element validation mechanism. That operator handles certain errors thrown by upstream operators in specific contexts, but its behavior depends on the operator and source. It does not itself provide a data structure for storing invalid records, error codes, or multiple errors for the same record. Explicit validation results make the downstream contract easier to understand and easier to test.

## 8. Testing Splitting into Two Groups

For a small batch, you can verify both the counts and contents of the two groups:

```java
Flux<Customer> customers = Flux.just(
    new Customer("a@example.com", 25),
    new Customer("invalid-email", 17),
    new Customer("b@example.com", 31)
);

Mono<ValidationReport<Customer>> report = validateAndSplit(customers);

StepVerifier.create(report)
    .assertNext(result -> {
        assertEquals(2, result.accepted().size());
        assertEquals(1, result.rejected().size());
        assertEquals("invalid-email",
            result.rejected().get(0).input().email());
        assertTrue(result.rejected().get(0).issues().stream()
            .anyMatch(issue -> issue.code().equals("EMAIL_INVALID")));
    })
    .verifyComplete();
```

This test confirms that the invalid record still appears in the report along with its specific reason, while valid records are retained. In addition, test boundary cases:

- All records are valid: the `rejected` list is empty.
- All records are invalid: the `accepted` list is empty.
- A single record has multiple errors: all errors are preserved in `issues`.
- Empty source: the report has two empty lists and completes normally.
- Asynchronous validation service fails: the pipeline emits `onError` or produces a separate operational-error type according to the chosen policy.
- Source has side effects: verify that branching does not cause upstream to run multiple times unexpectedly.

## 9. Choosing an Appropriate Representation

| Requirement | Appropriate Approach | Things to Watch Out For |
|---|---|---|
| Only need to skip invalid records | `filter` or `handle` | Does not retain the rejection reason |
| Need to know which records failed and why | `ValidationResult<T>` | Represent validation errors as data |
| Need to return a batch report with two lists | `publish` combined with `collectList` and `zip` | Only suitable when batch fits in memory limits |
| Need to persist valid and invalid records to two stores | `publish` combined with two consuming branches | Define ordering, consistency, and backpressure |
| Validation requires calling an asynchronous service | `flatMap` with bounded concurrency | Distinguish rule violations from operational failures |
| An operational failure on one record must not stop the batch | Result type with a dedicated operational-error branch | Do not disguise system errors as data errors |

When designing a pipeline, keep a clear boundary: **invalid data is a structured validation result; an error that prevents the pipeline from continuing is a reactive error signal**. Separating these two concepts lets the stream continue processing good records, preserves full rejection reasons, and keeps the system's error behavior predictable.
