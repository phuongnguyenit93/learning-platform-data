# Rejecting Out-of-Contract Data

When processing data with a sequential Stream, you must distinguish **an element that fails a business filter condition** from **data that violates the input contract**. `filter()` is used to select matching elements: if the predicate returns `false`, the element does not continue down the pipeline. That does not automatically mean the input data is valid. If a record violates an API precondition or mandatory structural rule, the application must reject it explicitly by throwing an exception or returning a validation error result.

A safe pattern for a finite batch is to validate the entire input first, and only then run the sequential filtering pipeline. This approach takes advantage of Stream laziness without letting an invalid element be skipped by a `filter()` or short-circuiting operation. It also prevents downstream processing from starting on a batch that is later discovered to contain out-of-contract data.

## Objectives

- Distinguish contract validation from business filtering.
- Choose the right rejection mechanism: throwing an exception, returning validation errors, or dropping an element per business policy.
- Check for null, blank strings, value ranges, and record invariants.
- Understand why validation placed inside a lazy pipeline might not run for every element.
- Validate an entire batch before filtering or executing side effects.
- Use sequential Streams with a clear processing order.
- Write pure predicates rather than using `filter()` as a place to hide errors.
- Design error messages with element position and violating field for easy data correction.

## 1. What Is an Input Contract?

An *input contract* describes the conditions a caller must satisfy when invoking an API or submitting data to a workflow. A contract may specify:

- The input collection must not be `null`.
- Every element must exist and must not be `null`.
- Identifiers must have non-empty content and a valid format.
- Quantities, prices, indices, or timestamps must fall within a valid range.
- Related fields must satisfy an invariant—for example, the end date is not before the start date.
- Enum or status values must belong to the set supported by the system.

For instance, an `Item` batch might require `code` to be non-blank and `quantity` to be greater than 0. These are data validity conditions. A condition such as `enabled == true` or `quantity >= 5` might merely be selection criteria for which items to process in the current step.

Do not merge both groups of conditions into a single predicate. When a record has `quantity == 2`, that record may be contract-valid yet ineligible for a campaign requiring at least 5 units. Conversely, a blank `code` makes the record invalid even if its quantity satisfies the filter criteria.

## 2. Contract Rejection vs. Filtering Out of Results

Decide clearly what each condition means:

| Case | Appropriate Behavior | Meaning |
| --- | --- | --- |
| Data violates API preconditions | Throw an exception or return validation errors | The caller supplied disallowed data |
| Valid record not matching current business criteria | `filter()` excludes it from results | The record is still valid, just not selected |
| Valid data waiting to be processed | Retain or enqueue per policy | Not a contract error |
| Correctable data needing per-field feedback | Return a list of validation errors | The caller can fix multiple errors at once |

Example:

~~~java
// Contract: quantity must be greater than 0.
if (item.getQuantity() <= 0) {
    throw new IllegalArgumentException("quantity must be positive");
}

// Business rule: select only enabled items with at least 5 units.
boolean eligible = item.isEnabled() && item.getQuantity() >= 5;
~~~

Do not use `filter(item -> item.getQuantity() > 0)` to hide contract-violating data if the caller needs to know the batch was invalid. The element vanishes from the result without reporting the cause, making data errors hard to spot and potentially skewing input statistics.

Conversely, do not throw an exception for every element that fails business selection criteria. A valid but unselected element usually just needs to be excluded from the filtered result.

## 3. Choosing the Appropriate Exception

For APIs receiving data directly from callers, common error types include:

| API/exception | When to Use |
| --- | --- |
| `Objects.requireNonNull(value, message)` | A mandatory parameter must not be `null` |
| `IllegalArgumentException` | A passed value fails the allowed range or format |
| `DateTimeParseException` | A date/time string cannot be parsed with the chosen formatter |
| Custom validation exception | Needs to carry multiple errors, error codes, or structured field locations |

Example:

~~~java
List<Item> items = Objects.requireNonNull(input, "input must not be null");

if (item.getQuantity() <= 0) {
    throw new IllegalArgumentException("quantity must be positive");
}
~~~

Messages should clearly state which field is wrong and what condition must be met. If data comes from a file or external API, include the record index, source ID, or field path so the caller can locate the exact spot.

Do not catch `Exception` or `Throwable` and ignore validation errors. If the caller needs to continue processing remaining valid records, model that as an import policy with partial acceptance and return both accepted and rejected lists with reasons; never silently swallow errors.

## 4. Why Should You Not Validate Only Inside filter?

Streams process lazily. Intermediate operations such as `filter()`, `map()`, and `peek()` only construct the pipeline. They execute when a terminal operation such as `collect()`, `forEach()`, `count()`, or `findFirst()` runs.

The following snippet might not check every element:

~~~java
Optional<Item> first = items.stream()
    .filter(item -> {
        validate(item);
        return item.isEnabled();
    })
    .findFirst();
~~~

`findFirst()` is a short-circuiting operation. Once the first matching element is found, the stream can stop. Subsequent elements might never be inspected; contract-violating data at the end of the collection could go completely undetected.

Similarly, `limit()`, `anyMatch()`, `noneMatch()`, and `findAny()` can stop the pipeline before all data is visited. `count()` or `collect()` usually traverses the entire stream for normal pipelines, but you should not rely on a specific terminal operation to guarantee validation if the stream could later be changed to short-circuit.

Placing validation inside `peek()` is even more misleading: `peek()` is primarily designed to observe elements as the pipeline runs, not to act as a contract-checking boundary. Side effects in a lazy pipeline depend on how much data is actually consumed.

## 5. Validating the Entire Batch Before Filtering

For a finite collection, the clear approach is:

1. Check the collection and create a snapshot of the elements.
2. Iterate through the entire snapshot to verify every element satisfies the contract.
3. If an error occurs, stop and report it before beginning business processing.
4. If all are valid, create a sequential stream and filter by business criteria.

~~~text
Input collection
      |
      v
Check null and contract for all elements
      |
      +---- Violation found ----> Reject batch / return validation errors
      |
      v
All elements valid
      |
      v
Sequential stream.filter(businessPredicate)
      |
      v
Selected results
~~~

This approach ensures that an invalid element at the end of the batch is still detected before any business predicates or downstream side effects begin.

Snapshotting with `new ArrayList<>(input)` ensures the pipeline processes the same list of references captured at the method boundary. If the caller can modify the collection concurrently, establish ownership or synchronize while creating the snapshot; copying the list itself does not make mutable objects inside it immutable.

## 6. Java 9 Example: Validate First, Then Filter Sequentially

The example below defines the contract:

- The input collection must not be `null`.
- Elements must not be `null`.
- `code` must have content after trimming.
- `quantity` must be greater than 0.

The business filter criteria after validation completes are that the item is enabled and has `quantity >= 5`. An item with `quantity == 2` is still valid but is not selected. An item whose `code` contains only whitespace violates the contract and causes the entire batch to be rejected.

**File:** `ContractFilteringDemo.java`

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

public class ContractFilteringDemo {
    private static final class Item {
        private final String code;
        private final boolean enabled;
        private final int quantity;

        Item(String code, boolean enabled, int quantity) {
            this.code = code;
            this.enabled = enabled;
            this.quantity = quantity;
        }

        String getCode() {
            return code;
        }

        boolean isEnabled() {
            return enabled;
        }

        int getQuantity() {
            return quantity;
        }
    }

    private static List<Item> validateContract(List<Item> input) {
        List<Item> snapshot = new ArrayList<>(
            Objects.requireNonNull(input, "input must not be null")
        );

        for (int index = 0; index < snapshot.size(); index++) {
            Item item = Objects.requireNonNull(
                snapshot.get(index), "input[" + index + "] must not be null");

            if (item.getCode() == null || item.getCode().trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "input[" + index + "].code must not be blank");
            }
            if (item.getQuantity() <= 0) {
                throw new IllegalArgumentException(
                    "input[" + index + "].quantity must be positive");
            }
        }

        return snapshot;
    }

    private static List<String> selectEligible(List<Item> input) {
        List<Item> validItems = validateContract(input);

        return validItems.stream()
            .sequential()
            .filter(Item::isEnabled)
            .filter(item -> item.getQuantity() >= 5)
            .map(Item::getCode)
            .collect(Collectors.toList());
    }

    public static void main(String[] args) {
        List<Item> validBatch = Arrays.asList(
            new Item("A-100", true, 10),
            new Item("B-200", false, 12),
            new Item("C-300", true, 2),
            new Item("D-400", true, 7)
        );
        System.out.println("eligible: " + selectEligible(validBatch));

        List<Item> invalidBatch = Arrays.asList(
            new Item("E-500", true, 8),
            new Item(" ", true, 3)
        );
        try {
            selectEligible(invalidBatch);
            throw new AssertionError("Invalid input was accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("rejected: " + expected.getMessage());
        }
    }
}
~~~

Compile and run with JDK 9 or later:

~~~text
javac --release 9 ContractFilteringDemo.java
java ContractFilteringDemo
~~~

Output:

~~~text
eligible: [A-100, D-400]
rejected: input[1].code must not be blank
~~~

### 6.1. Explanation

`validateContract()` checks the collection, creates a snapshot, and iterates over all elements by index order. If an element is `null` or has an invalid field, the method throws an exception including the index and field name.

`selectEligible()` creates a Stream only after `validateContract()` returns successfully. `.stream()` creates a sequential stream; `.sequential()` explicitly indicates the pipeline is processed sequentially. The two subsequent `filter()` calls are business criteria and no longer carry contract-checking responsibility.

In the invalid batch, element `E-500` precedes the record with a blank code. However, no filter results are returned and no business actions execute before validation completes. The error in the second element is caught before the pipeline.

## 7. When to Return a List of Validation Errors Instead of Failing Fast?

Throwing an exception immediately at the first error suits APIs that should stop when a precondition fails, such as a method accepting a single configuration. For file imports or multi-field forms, callers often want to know all errors in a single submission.

A dedicated result type can be used:

~~~java
final class ValidationError {
    private final int index;
    private final String field;
    private final String message;

    // Constructor and getters omitted in this structural example.
}
~~~

Workflow when collecting all errors:

1. Iterate through the entire input.
2. For each element, check all independent conditions.
3. Add errors to the list when violations occur.
4. Run business filtering only if the error list is empty, or explicitly return accepted/rejected items per a partial import policy.

Never return a success list while silently dropping invalid records if the caller needs to know that data was rejected. Results should show the accepted count, rejected count, and reasons.

### 7.1. Fail-Fast vs. Aggregate Validation

| Approach | Advantage | Trade-off |
| --- | --- | --- |
| Fail-fast exception | Simple control flow, stops immediately when contract fails | Caller usually sees only the first error |
| Aggregate validation | Caller can fix multiple errors at once | Requires result types, error codes, and clear error reporting structure |
| Partial acceptance | Can process remaining valid records | Must clearly declare partial semantics and record errors per item |

Choose the policy based on the API contract. Do not turn fail-fast into partial acceptance by catching exceptions inside `filter()`.

## 8. Sequential Streams and Processing Order

`Collection.stream()` creates a sequential stream. With sources that have an encounter order like `List`, elements are traversed in encounter order when the pipeline is sequential.

~~~java
List<String> result = items.stream()
    .sequential()
    .filter(Item::isEnabled)
    .map(Item::getCode)
    .collect(Collectors.toList());
~~~

Sequential streams fit when input order matters or a simple pipeline needs sequential processing. However, sequential execution does not automatically create a transaction, does not roll back side effects, and does not make data valid. If a pipeline writes to a database or sends messages, a failure on a later element can happen after earlier elements have already been processed.

That is why you must validate the batch before any side effect when the contract requires rejecting the entire batch if any element is invalid.

## 9. Predicates Should Be Pure and Express Only Filter Conditions

A predicate in `filter()` should answer one clear question: should this contract-valid element be kept under current business rules?

~~~java
Predicate<Item> eligible = item ->
    item.isEnabled() && item.getQuantity() >= 5;

List<Item> selected = validatedItems.stream()
    .filter(eligible)
    .collect(Collectors.toList());
~~~

Avoid predicates with side effects such as synchronous logging, updating shared counters, or mutating input elements. Avoid throwing exceptions for conditions that merely mean "not selected"; use `false` for normal exclusion.

If a predicate needs to parse or convert data that can fail, parse and validate at the boundary before creating the pipeline, or use a result type that explicitly represents errors. Do not hide an implicit parse inside a predicate where readers cannot easily tell why a filter might throw an exception.

## 10. Data From Strings, Files, or External APIs

External data often arrives as strings and must be converted to domain types before filtering. Example:

~~~java
int quantity;
try {
    quantity = Integer.parseInt(rawQuantity);
} catch (NumberFormatException failure) {
    throw new IllegalArgumentException(
        "quantity must be an integer", failure);
}

if (quantity <= 0) {
    throw new IllegalArgumentException("quantity must be positive");
}
~~~

Do not use `filter(raw -> canParse(raw))` if unparseable data must be reported to the caller. If business rules allow skipping unparseable lines, that is a separate import policy; count and report the dropped lines instead of staying silent.

For dates and times, use `java.time` and specified formatters; for enums, validate against supported values; for monetary amounts, use `BigDecimal` and explicit scale/rounding rules. Do not coerce invalid values into `0` or `null`, because that distorts data semantics.

## 11. Short-Circuiting and Unbounded Data Sources

Validating everything before filtering works for finite batches. For infinite Streams, network iterators, or very large data sources, you cannot wait for the entire source before starting processing.

In streaming cases, define a per-element contract and validate immediately before an element enters processing. Understand that short-circuiting terminal operations may stop before the source is exhausted; thus you cannot claim the entire source was validated if the pipeline did not consume it all.

For example, `findFirst()` only needs the first element satisfying the predicate. It does not verify that subsequent elements do not violate the contract. If the system must guarantee an entire file or batch is error-free before committing, use a dedicated validation pass or staging followed by commit once verified.

## 12. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Using `filter()` to silently drop out-of-contract records | Caller does not know data was rejected | Validate and report errors clearly before filtering |
| Throwing exceptions for every element failing business criteria | Confuses normal exclusion with contract violations | Predicate returns `false` for valid-but-unselected items |
| Placing validation in the pipeline then calling `findFirst()` | Short-circuiting may skip invalid elements later in the source | Validate the entire batch before the pipeline |
| Using `peek()` to check contracts | `peek()` is lazy and runs only when elements are consumed | Use an explicit validation step |
| Catching exceptions and continuing as if no error occurred | Invalid data disappears and results misrepresent the batch | Fail-fast or return rejected items with reasons |
| Checking only elements retained by the filter | Excluded records may still violate the contract | Validate before applying business predicates |
| Assuming sequential streams guarantee rollback | Sequential refers only to execution order, not transactions | Validate before side effects; use transactions/staging for atomic batches |
| Using mutable objects and mutating them during filtering | Results depend on timing and can cause races | Use immutable DTOs or synchronize ownership |
| Turning invalid data into default values | Hides source errors and corrupts business meaning | Preserve parse/validation errors and report position |
| Assuming `findFirst()` validated the entire source | It is a short-circuiting operation | Claim full validation only after traversing the entire source |

## 13. Best Practices

1. Explicitly document the contract of the collection and each element at the API boundary.
2. Use `Objects.requireNonNull()` for mandatory non-null parameters.
3. Use `IllegalArgumentException` or structured domain errors for out-of-range values.
4. Distinguish contract violations from business conditions used to select elements.
5. For finite batches, validate everything before constructing the filtering pipeline.
6. Use `.stream()` or `.sequential()` when sequential processing in encounter order is required.
7. Keep predicates pure, side-effect-free, and free of hidden parse failures.
8. Do not rely on `peek()` or short-circuiting operations to verify an entire batch.
9. When multiple errors must be reported, return an aggregate validation result; for partial acceptance, clearly report rejected records.
10. Validate before writing to databases, sending messages, or performing non-rollbackable side effects.
11. Use immutable inputs or stable snapshots when processing batches.
12. Include position and field names in error messages so callers can fix the right data.

## 14. Self-Check

- What does `filter()` do when a predicate returns `false`? Removes the element from the pipeline results.
- Should a valid record that fails business selection criteria throw an exception? Usually no; the predicate returns `false`.
- When should you reject with an exception? When data violates contract preconditions or invariants.
- Why can validation inside `filter()` miss errors? Pipelines are lazy and short-circuiting terminal operations can stop early.
- How do you ensure every element of a finite batch is checked before filtering? Iterate and validate the entire batch before creating the business pipeline.
- Is `List.stream()` parallel? No, it is a sequential stream.
- Does a sequential stream automatically roll back side effects? No.
- Is `peek()` appropriate as a validation boundary? No; it is an intermediate operation intended for observation.
- What approach should be used when all errors need to be reported? Aggregate validation results with position/field/error codes.
- When is partial acceptance appropriate? When the import contract explicitly declares accepting valid records and returns full rejected items with reasons.
- Can you assert an infinite source was completely validated after `findFirst()`? No.

Key takeaway: **`filter()` selects business-eligible data; validation rejects out-of-contract data.** For finite batches, validate everything first and then filter sequentially so errors in later elements are never hidden.