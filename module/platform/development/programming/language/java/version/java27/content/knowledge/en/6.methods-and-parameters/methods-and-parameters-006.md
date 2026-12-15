# Method Contract Design and Input Validation

A Java method can compile cleanly yet still be hard to use or error-prone if callers do not know what data is allowed, what state the method will mutate, what the result means, or what errors can occur. A method contract solves that problem by clearly describing the responsibilities of both the caller and the implementation.

Good contract design makes APIs easier to understand, easier to test, and safer when receiving data from users, files, network services, or external libraries. With Java 27, you can combine data types, records, utilities in **java.util.Objects**, exceptions, and Javadoc to express and enforce these conditions.

This article uses language rules and APIs supported in Java SE 27. Refer to [Java Language Specification 27 – Method Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.4), [Method Invocation Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.12), [Java SE 27 API – Objects](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Objects.html), and [Oracle Secure Coding Guidelines for Java SE](https://www.oracle.com/java/technologies/javase/seccodeguide.html), version 11.1 updated November 2026.

## 1. What Does a Method Contract Consist Of?

A contract describes how a method may be called and what callers can expect after the method finishes. A clear contract typically includes the following components:

| Component | Question to Answer | Example |
| --- | --- | --- |
| Precondition | What data or state must the caller supply? | Customer ID is non-null and non-empty |
| Postcondition | If the method succeeds, what properties does the result have? | Returns a unique booking reference |
| Invariant | What condition must always hold for the object or data? | End date must be after start date |
| Side effect | Does the method mutate state, write data, or call external services? | Persists a transaction and generates a transaction ID |
| Error conditions | Which cases lead to exceptions or failure results? | Throws IllegalArgumentException if guest count exceeds limit |
| Operational limits | How much data can the method handle at most, or what performance expectations apply? | Rejects lists with more than 100,000 elements |

For example, a booking method could be described as follows:

- Precondition: booking request is non-null; customer ID is valid; end date is after start date; guest count is within the permitted limit.
- Postcondition: on success, returns a booking reference and confirmed time details.
- Side effect: creates a booking record in the system.
- Error conditions: invalid parameters are rejected; sold-out rooms or storage service failures are reported with the corresponding error types.

A contract is not just a checklist. It is also an agreement between components in a program. The caller is responsible for satisfying the published preconditions; the method is responsible for guaranteeing the postconditions on successful execution and reporting errors according to the contract when it cannot complete.

Java does not automatically enforce every precondition or postcondition. The compiler checks type and syntax rules; checking values, state, side effects, and domain rules must be expressed in code, documentation, and tests.

## 2. Designing Understandable Method Signatures

### 2.1. Method Names and Parameter Names Must Express Intent

A method name should describe a concrete action or result. Parameter names should indicate what the data represents and its unit if applicable.

~~~~java
// Generic names that do not convey units or meaning
double calculate(double value, double rate);

// More specific names
Money calculateInterest(Money principal, BigDecimal annualRate);
~~~~

In the second example, the reader immediately recognizes a method calculating interest from a principal amount and an annual interest rate. For numeric parameters, express units in the name or data type, such as **timeoutMillis**, **distanceMeters**, **amountInCents**. This reduces the chance of confusing seconds with milliseconds or meters with kilometers.

Avoid overly short names like **x**, **data**, **value** when context is not obvious. Good names help callers understand the signature without opening the implementation.

### 2.2. Choosing Parameter Types That Express Constraints

Parameter types are part of the contract. Choose types close to the domain concept and level of abstraction the method requires:

| Need | Type to Consider | Reason |
| --- | --- | --- |
| A countable integer quantity | int or long | Represents integral values |
| A ratio requiring decimal precision | BigDecimal | Controls decimal arithmetic |
| A calendar date without time | LocalDate | Avoids manual date string parsing |
| An exact point on the timeline | Instant | Represents a moment in time |
| An ordered group of values | List<T> | Callers can pass various List implementations |
| A set of unique values | Set<T> | The type expresses the uniqueness rule |
| Key-value pairs | Map<K, V> | Expresses a mapping |
| A state from a finite set | enum | Restricts invalid values |

Prefer accepting appropriate interfaces such as **List**, **Set**, **Collection**, **Map** instead of requiring a concrete implementation class when the method does not depend on features specific to that class. For example, a method that only iterates over data often only needs **Collection<T>** or **Iterable<T>**.

For data with cohesive validation rules, create a dedicated domain type or record to group related fields. A record can enforce invariants right at creation time:

~~~~java
import java.math.BigDecimal;
import java.util.Objects;

record PaymentRequest(String orderId, BigDecimal amount) {
    PaymentRequest {
        orderId = Objects.requireNonNull(orderId, "orderId").strip();
        amount = Objects.requireNonNull(amount, "amount");

        if (orderId.isBlank()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
    }
}
~~~~

Records fit value-carrying data and can guard basic constraints at instantiation time. However, a record only generates data components and standard behavior automatically; it does not automatically know application business rules. Invariants must still be checked in constructors or appropriate methods.

### 2.3. Keeping Parameter Counts Only as Large as Necessary

A method with too many independent parameters is often hard to call correctly and hard to read:

~~~~java
createBooking(customerId, roomId, startDate, endDate,
              guestCount, breakfast, airportPickup, note);
~~~~

If values frequently travel together and form a meaningful concept, group them into a request type:

~~~~java
createBooking(bookingRequest);
~~~~

Do not create a record just to bundle unrelated parameters. A dedicated parameter type should represent a named concept with clear rules and lifecycle.

### 2.4. Avoiding Boolean Parameters That Obscure Signatures

A boolean parameter at a call site often fails to clarify its meaning:

~~~~java
generateReport(report, true);
~~~~

Readers must open the declaration to know whether **true** means export PDF, send email, or overwrite a file. An enum can replace it:

~~~~java
enum ReportFormat {
    PDF,
    CSV
}

generateReport(report, ReportFormat.PDF);
~~~~

Or create methods with names expressing separate actions if the two flows are genuinely distinct. Not every boolean needs replacement; booleans remain suitable when the meaning at the call site is already obvious, such as **isActive()** or **contains(value)**.

### 2.5. Using Overloading and Varargs Intentionally

Overloading is useful when the same action has several reasonable calling forms:

~~~~java
void sendMessage(String recipient, String message);
void sendMessage(String recipient, String message, Duration timeout);
~~~~

Overloads should have consistent semantics and avoid ambiguity when passing **null**, numeric literals, or lambdas. Do not create excessive overloads merely to simulate optional parameters.

Varargs is suitable when the number of arguments varies and all share the same type:

~~~~java
void logEvents(String category, String... events);

logEvents("payment", "created", "authorized", "completed");
~~~~

The varargs parameter must be last in the parameter list. Inside the method, it is handled as an array. If the method retains a reference to that array after returning or shares it with another component, consider copying it to prevent callers from modifying data unexpectedly.

## 3. Clearly Defining Null and Empty-Data Policies

### 3.1. Distinguishing Null, Empty Strings, and Whitespace-Only Strings

For a String parameter, there are at least three cases to consider:

| Value | Possible Meaning |
| --- | --- |
| null | No reference or not supplied |
| Empty string: "" | A string value exists but contains zero characters |
| Whitespace-only string | Contains characters but no meaningful content per business rules |

Do not automatically treat these three cases as identical. For example, a notes field may allow an empty string, whereas a customer ID requires non-blank content.

Java provides **String.isEmpty()** and **String.isBlank()**. isBlank checks whether a string is empty or contains only whitespace characters as defined by the API:

~~~~java
String customerName = Objects.requireNonNull(rawName, "rawName").strip();

if (customerName.isBlank()) {
    throw new IllegalArgumentException("customerName must not be blank");
}
~~~~

**strip()** removes leading and trailing whitespace according to the API's Unicode rules. Only normalize with strip when the contract permits it; for passwords, identifiers, or data where whitespace is significant, arbitrarily stripping characters can alter the caller's data.

### 3.2. Using Objects.requireNonNull for Required Parameters

When a reference parameter must have a value, **Objects.requireNonNull** expresses the intent directly:

~~~~java
import java.util.Objects;

public void publish(Event event) {
    Objects.requireNonNull(event, "event");
    // Process event after confirming it is non-null.
}
~~~~

The method returns the non-null reference itself, so it can be assigned immediately when needed:

~~~~java
this.repository = Objects.requireNonNull(repository, "repository");
~~~~

If null is an accepted value with its own meaning, document it in the contract and handle it intentionally. Do not use requireNonNull for parameters permitted to be absent.

### 3.3. Optional Is Primarily for Expressing Potentially Absent Return Results

**Optional<T>** usually fits return values that may not exist:

~~~~java
Optional<Customer> findCustomer(CustomerId id);
~~~~

The caller must handle the absent case:

~~~~java
Customer customer = findCustomer(id)
        .orElseThrow(() -> new CustomerNotFoundException(id));
~~~~

For method parameters, consider accepting the domain type directly and explicitly defining whether null is accepted. Using Optional as a parameter does not automatically clarify the contract; it can introduce extra wrapping and awkward call sites. Do not call **Optional.get()** without verifying presence; methods such as **orElseThrow**, **orElse**, **orElseGet**, and **ifPresent** usually express intent more clearly.

## 4. Validating Values by Data Type

### 4.1. Numeric Range Validation

Types int or long guarantee an integer within the type's representational range, but do not guarantee the value makes business sense. For example, guest count must be greater than 0 and not exceed a limit:

~~~~java
public void reserve(int guestCount) {
    if (guestCount < 1 || guestCount > 8) {
        throw new IllegalArgumentException(
                "guestCount must be between 1 and 8");
    }
}
~~~~

Check boundary values, negative values, zero, and values exceeding limits. For monetary amounts or decimal rates requiring precision, consider **BigDecimal** instead of using double and comparing with exact equality.

Integer arithmetic can overflow without throwing an exception automatically. When the contract requires overflow detection, use Math's exact methods:

~~~~java
int total;
try {
    total = Math.addExact(currentTotal, newAmount);
} catch (ArithmeticException exception) {
    throw new IllegalArgumentException("total is too large", exception);
}
~~~~

Methods such as **Math.addExact**, **subtractExact**, **multiplyExact**, and **toIntExact** report ArithmeticException if the result cannot be represented by the target type. Choose handling appropriate to the contract; do not ignore overflow errors if the result can affect money, capacity limits, or access control.

### 4.2. Index and Range Validation

A valid index must fall between 0 and length - 1. Java SE provides checking utilities in **Objects**:

~~~~java
int checkedIndex = Objects.checkIndex(index, values.length);
~~~~

For subranges, you can use **checkFromToIndex** or **checkFromIndexSize**:

~~~~java
import java.util.Arrays;
import java.util.Objects;

static byte[] copySegment(byte[] source, int offset, int size) {
    Objects.requireNonNull(source, "source");
    Objects.checkFromIndexSize(offset, size, source.length);
    return Arrays.copyOfRange(source, offset, offset + size);
}
~~~~

**checkFromIndexSize** verifies that the segment starting at offset with size elements fits within the array bounds. Using this API avoids hand-written checks that are vulnerable to integer overflow when computing offset + size. The index-checking methods throw IndexOutOfBoundsException if the range is invalid.

There is no need to redundantly re-check a condition already guaranteed by the contract of a called API, unless your method needs to surface a more specific error type or message.

### 4.3. Collection Validation

For List, Set, or Map, the contract should specify:

- Whether the collection is allowed to be null.
- Whether an empty collection is valid.
- Whether null elements are allowed.
- Whether there is a limit on element count or data size.
- Whether ordering and duplicate elements are significant.
- Whether the method retains a reference to or modifies the caller's collection.

For example, an API requiring a non-null list of permission codes without null elements and with at most 20 elements:

~~~~java
import java.util.List;
import java.util.Objects;

static List<String> validatePermissions(List<String> permissions) {
    List<String> snapshot = List.copyOf(
            Objects.requireNonNull(permissions, "permissions"));

    if (snapshot.size() > 20) {
        throw new IllegalArgumentException(
                "at most 20 permissions are allowed");
    }

    for (String permission : snapshot) {
        if (permission.isBlank()) {
            throw new IllegalArgumentException(
                    "permission must not be blank");
        }
    }

    return snapshot;
}
~~~~

**List.copyOf** creates an unmodifiable list from the input data and rejects null elements. Keeping a snapshot lets the method work on its own set of elements rather than continuing to depend on a collection the caller might mutate.

If the collection can be modified concurrently while being copied, an appropriate synchronization convention or input type is needed. Copying does not automatically produce an atomic snapshot for every concurrently mutable collection type.

### 4.4. Date and Time-Interval Validation

With date and time types in java.time, validate relationships between values instead of accepting unparsed date strings:

~~~~java
static void validatePeriod(LocalDate startDate, LocalDate endDate) {
    Objects.requireNonNull(startDate, "startDate");
    Objects.requireNonNull(endDate, "endDate");

    if (!endDate.isAfter(startDate)) {
        throw new IllegalArgumentException(
                "endDate must be after startDate");
    }
}
~~~~

The contract should state clearly whether the interval includes the end date. For instance, bookings typically use [startDate, endDate), where startDate is included and endDate is the checkout date, not counted as a stay night.

Avoid passing free-form formatted strings deep into business layers. Parse data at the ingress boundary, convert it into domain types such as LocalDate, Instant, or Duration, and pass well-typed values into internal methods.

## 5. Validation Order and Protecting Input Data

### 5.1. Validating at Trust Boundaries

Data can enter a method from many sources: user interfaces, HTTP requests, files, environment variables, message queues, plugins, or external libraries. Do not assume data is valid simply because an earlier layer checked it.

A typical sequence:

1. Receive data at the system boundary.
2. Parse and normalize according to published rules.
3. Make defensive copies if the input can be mutated.
4. Validate types, nulls, value ranges, sizes, and cross-field relationships.
5. Re-validate conditions right before sensitive operations if data or state may have changed.
6. Execute business logic and return the result per contract.

The Oracle Secure Coding Guidelines emphasize validating untrusted data before use, re-validating in context before sensitive operations, and performing validation after defensive copying when input is mutable. See [Guideline 5-1: Validate inputs](https://www.oracle.com/java/technologies/javase/seccodeguide.html#input-validation) and [Guideline 6-3: Create safe copies of mutable and subclassable input values](https://www.oracle.com/java/technologies/javase/seccodeguide.html).

### 5.2. Copy Mutable Data Before Relying on Validation Results

Arrays and collections can change after being passed into a method. If you validate an object and then keep using that same reference over time, another component could modify the data in between.

Example with an array:

~~~~java
static int[] normalizeScores(int[] input) {
    Objects.requireNonNull(input, "input");
    int[] snapshot = input.clone();

    for (int score : snapshot) {
        if (score < 0 || score > 100) {
            throw new IllegalArgumentException("score out of range");
        }
    }

    return snapshot;
}
~~~~

The method validates and returns its own copy. The caller can mutate the original array afterward without altering the validated snapshot. For collections, you can use **List.copyOf**, **Set.copyOf**, or **Map.copyOf** when the collection semantics fit the requirements.

Shallow copying only isolates the outer structure. If elements are mutable objects, references to individual objects remain shared. When the contract demands full data independence, design object copying or convert data into appropriate immutable types.

### 5.3. Distinguishing Validation, Normalization, and Sanitization

These three operations serve different goals:

| Operation | Purpose | Example |
| --- | --- | --- |
| Validation | Determines whether data satisfies rules | Rejecting guest count of 0 |
| Normalization | Converts equivalent data into a canonical form per contract | Trimming leading/trailing whitespace on customer ID if permitted by business rules |
| Context-specific sanitization or encoding | Prepares data before placing it into a context with special rules | Encoding data for HTML display or using parameter binding for SQL queries |

Do not use arbitrary character stripping to turn invalid data into apparently valid data. For formats such as URLs, file paths, or resource names, use appropriate parsing APIs and apply business rules to the parsed result. Simple regexes are no substitute for understanding the syntax and semantics of a format.

Validation also does not replace output encoding. A string valid as a display name may still contain characters that require encoding when rendered in HTML; a syntactically valid string is not automatically safe as a SQL table name or expression.

### 5.4. Validating Resource Limits

Input data can be syntactically valid yet too large to process safely. The contract should establish limits appropriate to the domain:

- Maximum collection element count.
- Maximum string length.
- Maximum file or payload size.
- Maximum page count, record count, or nesting depth.
- Maximum timeouts and retry counts.

Check limits before allocating large arrays, decompressing, parsing, or performing expensive computations. When calculating sizes from multiple parameters, check for integer overflow and bound the result. Validating an individual input value in isolation may not suffice if combinations of values lead to excessive consumption.

## 6. Choosing Exceptions Appropriate to the Contract

Exceptions are part of how a method communicates that it cannot complete an operation according to its contract. Choose the exception type based on the cause and the caller's responsibility.

| Scenario | Typically Appropriate Exception | Example |
| --- | --- | --- |
| Required parameter is null | NullPointerException | Objects.requireNonNull(request, "request") |
| Value has the right type but is outside the valid domain | IllegalArgumentException | Negative quantity or end date before start date |
| Index or range is out of bounds | IndexOutOfBoundsException | Objects.checkIndex(index, length) |
| Current state does not permit the operation | IllegalStateException | Calling complete() after transaction is closed |
| Environmental error the caller can handle | Checked exception or published domain exception | File read error, communication error, or storage failure |
| Error preventing safe continuation | Appropriate exception propagated to handling layer | Configuration or system error handled at orchestration layer |

Do not use IllegalArgumentException for every error. For example, a structurally valid request for a non-existent account is a different business outcome from malformed parameters. Use domain exceptions or dedicated result types if callers need to distinguish those situations.

### 6.1. Checked and Unchecked Exceptions

Checked exceptions are declared in the **throws** clause and require callers to handle or redeclare them. They fit when the caller can decide how to recover from an expected failure condition.

Unchecked exceptions comprise RuntimeException and its subclasses. They typically indicate invalid arguments, improper state, or programming errors that callers cannot recover from via an ordinary handling branch.

Do not turn every error into an unchecked exception just to reduce declarations. Conversely, do not declare checked exceptions for every precondition violation. Consider what the caller needs to know and what it can do when the error occurs.

### 6.2. Do Not Swallow Exceptions or Return Fake Values

The following code hides errors:

~~~~java
int parseQuantity(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException exception) {
        return 0;
    }
}
~~~~

If 0 is a valid value, callers cannot distinguish an input of 0 from malformed input. Propagate the error or convert to a result type that explicitly expresses failure:

~~~~java
int parseQuantity(String text) {
    Objects.requireNonNull(text, "text");
    int quantity = Integer.parseInt(text);

    if (quantity < 0) {
        throw new IllegalArgumentException("quantity must not be negative");
    }
    return quantity;
}
~~~~

If additional context is needed, preserve the cause by passing the original exception to the new exception's constructor. Never catch and ignore, and never merely log and continue as if the operation succeeded.

### 6.3. Do Not Use `assert` to Validate External Data

**assert** is suited for expressing internal assumptions during development and debugging. Assertions can be disabled when the JVM runs without assertions enabled, so do not use assert as a mandatory mechanism for protecting public APIs or untrusted data.

~~~~java
// Do not use for public input contracts:
assert amount.signum() > 0;

// Real check that is always executed:
if (amount.signum() <= 0) {
    throw new IllegalArgumentException("amount must be positive");
}
~~~~

## 7. Publishing Contracts with Javadoc

Javadoc helps callers understand preconditions, postconditions, and errors without reading the implementation. For public methods or shared APIs, document:

- The meaning and unit of each parameter.
- Which parameters can be null, and whether collections may be empty.
- Value ranges, cross-parameter rules, and data limits.
- The return value, absent-result cases, and ownership of returned data.
- Side effects and state that the method may mutate.
- Exceptions that callers may handle.

Example:

~~~~java
/**
 * Calculates the total price for a requested number of tickets.
 *
 * @param unitPrice non-null price for one ticket; must not be negative
 * @param quantity number of tickets; must be between 1 and 100
 * @return the exact product of unitPrice and quantity
 * @throws NullPointerException if unitPrice is null
 * @throws IllegalArgumentException if unitPrice is negative or
 *         quantity is outside the supported range
 */
public BigDecimal calculateTotal(BigDecimal unitPrice, int quantity) {
    Objects.requireNonNull(unitPrice, "unitPrice");

    if (unitPrice.signum() < 0) {
        throw new IllegalArgumentException("unitPrice must not be negative");
    }
    if (quantity < 1 || quantity > 100) {
        throw new IllegalArgumentException("quantity must be between 1 and 100");
    }

    return unitPrice.multiply(BigDecimal.valueOf(quantity));
}
~~~~

Postcondition descriptions must be precise. If a method performs rounding, specify the scale and rounding mode; the example above performs no rounding and returns the BigDecimal product. Javadoc must stay in sync with source code, otherwise the documented contract becomes misleading.

## 8. Comprehensive Example: Validating a Booking Request

The example below uses a record to represent the request, validates invariants when creating the record, and publishes the contract for the service method. The booking-reference generation simply illustrates returning a result; a real application would add availability checks and persistence inside an appropriate transaction.

~~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

record BookingRequest(
        String customerId,
        LocalDate startDate,
        LocalDate endDate,
        int guestCount,
        List<String> options) {

    BookingRequest {
        customerId = Objects.requireNonNull(customerId, "customerId").strip();
        startDate = Objects.requireNonNull(startDate, "startDate");
        endDate = Objects.requireNonNull(endDate, "endDate");
        options = List.copyOf(Objects.requireNonNull(options, "options"));

        if (customerId.isBlank()) {
            throw new IllegalArgumentException("customerId must not be blank");
        }
        if (!endDate.isAfter(startDate)) {
            throw new IllegalArgumentException("endDate must be after startDate");
        }
        if (guestCount < 1 || guestCount > 8) {
            throw new IllegalArgumentException("guestCount must be between 1 and 8");
        }
        if (options.size() > 5) {
            throw new IllegalArgumentException("at most 5 options are allowed");
        }
        for (String option : options) {
            if (option.isBlank()) {
                throw new IllegalArgumentException("option must not be blank");
            }
        }
    }
}

record BookingReceipt(
        UUID reference,
        String customerId,
        LocalDate startDate,
        LocalDate endDate,
        int guestCount) {
}

final class BookingService {

    /**
     * Creates a booking receipt for a validated request.
     *
     * @param request non-null booking request
     * @return receipt containing a new booking reference
     * @throws NullPointerException if request is null
     */
    public BookingReceipt createBooking(BookingRequest request) {
        Objects.requireNonNull(request, "request");

        // A real service would check availability and persist atomically here.
        return new BookingReceipt(
                UUID.randomUUID(),
                request.customerId(),
                request.startDate(),
                request.endDate(),
                request.guestCount());
    }
}

public class BookingDemo {
    public static void main(String[] args) {
        BookingRequest request = new BookingRequest(
                "customer-1024",
                LocalDate.of(2026, 12, 10),
                LocalDate.of(2026, 12, 12),
                2,
                List.of("breakfast", "late-checkout"));

        BookingReceipt receipt = new BookingService().createBooking(request);
        System.out.println(receipt);
    }
}
~~~~

In this example:

1. The record accepts data and verifies that required parameters are non-null.
2. customerId is normalized per contract using strip; an empty string after normalization is rejected.
3. The date range is checked by the relationship between startDate and endDate.
4. guestCount and options count are bounded by policy.
5. List.copyOf creates an unmodifiable snapshot and rejects null elements.
6. The service method verifies request is non-null before using it.
7. Javadoc states the conditions and errors callers need to know.

This example shows that input validation can live at multiple layers. The record protects basic validity of request data; the service validates parameters at its method boundary and handles rules that depend on system state such as room availability.

## 9. Testing Method Contracts

Tests should be driven by the published contract. For each method, identify valid inputs, invalid inputs, and observable postconditions.

| Test Category | Example Case | Expected Outcome to Verify |
| --- | --- | --- |
| Valid values | Guest count is 1 or 8 | Accepted when within bounds |
| Lower boundary | Guest count is 0 | Throws the published exception |
| Upper boundary | Guest count is 9 | Throws the published exception |
| Null | Required parameter is null | Throws NullPointerException at the defined boundary |
| Empty string | customerId is empty string | Rejected |
| Whitespace string | customerId has only whitespace | Rejected after normalization |
| Parameter relationship | endDate equals startDate | Rejected |
| Collection | List contains null or too many elements | Rejected per contract |
| Mutable data | Caller modifies original collection after creating request | Stored snapshot does not change |
| Overflow | Sum exceeds type representation | Method detects overflow or applies published policy |
| Side effects | Operation fails midway | State is not left partially updated contrary to contract |

In addition to testing individual cases, test combinations of related parameters. For example, startDate may be valid alone and endDate valid alone, yet the combination is invalid if endDate is not after startDate.

For methods with side effects, inspect state both before and after the call. Throwing an exception does not mean prior mutations are automatically rolled back; atomicity must be ensured through transaction design or appropriate mechanisms.

## 10. Common Design Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Not stating whether null is allowed | Callers guess handling and hit NullPointerException in hard-to-trace places | Document null policy explicitly and validate right at the boundary |
| Using String for every kind of identifier | Mixing up customer ID, order ID, or status | Create domain types or enums when meanings are distinct |
| Validating only data types without value ranges | Negative numbers or huge values slip into business logic | Validate ranges, limits, and cross-parameter relationships |
| Assuming an earlier layer already validated data | Data can change or arrive via another path | Validate in context at the point of use |
| Validating a collection and keeping the mutable reference | Data can be mutated after validation | Make a defensive copy and then validate the snapshot |
| Computing offset + size without checking overflow | Invalid ranges can bypass checks | Use Objects.checkFromIndexSize |
| Using assert to validate public parameters | Checks may not run when assertions are disabled | Use runtime checks and appropriate exceptions |
| Catching exceptions and returning default values | Masks invalid data and execution failures | Propagate errors or use a result type expressing failure |
| Not documenting side effects | Callers do not know whether state or input data is mutated | Describe side effects and data ownership |
| Returning internal mutable references | Callers can corrupt object state | Return copies or unmodifiable structures |
| Packing multiple rules into one boolean | Call sites become hard to read and extend | Use enums, request types, or specifically named methods |

## 11. Method Design Checklist

- [ ] Method name clearly expresses the action or result.
- [ ] Parameter names and types convey meaning, units, and abstraction level.
- [ ] Contract specifies required parameters, null policy, and empty-data handling.
- [ ] Value ranges, size limits, and cross-parameter relationships are explicitly stated.
- [ ] Data types are chosen to rule out invalid states representable via the type system.
- [ ] Mutable data is copied if the method requires a stable snapshot.
- [ ] Validation occurs at trust boundaries and close to sensitive operations when needed.
- [ ] Exceptions accurately reflect the cause and are published to callers.
- [ ] Side effects, postconditions, and ownership of returned data are documented.
- [ ] Tests cover valid values, nulls, boundaries, out-of-range values, overflow, and mutating data.

Good method contract design starts by clarifying what callers must supply and what they can expect. When signatures, data types, input validation, exceptions, and documentation all express the same rules, methods become easier to use and easier to safeguard. Java 27 provides the types and utilities needed to turn many conditions into clear, enforceable, and testable checks.
