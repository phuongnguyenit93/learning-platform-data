# InvalidUseOfMatchersException and Misusing Argument Matchers

> **Chapter:** Troubleshooting. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson helps diagnose `InvalidUseOfMatchersException` in Mockito, especially when mixing literal values with argument matchers in the same call. Learners will understand what matchers are for, why matchers are not ordinary input data, how to fix stubbing/verification, handle `null` and primitive types, use `argThat`/`ArgumentCaptor` in the right places, and keep Java tests readable and resilient to refactoring.

## 1. Identifying the Error and Its Most Common Cause

`InvalidUseOfMatchersException` is Mockito's error when argument matchers are used invalidly. The most common case is **a mock call having at least one matcher while remaining arguments pass literals directly**.

Wrong example:

```java
when(repository.find(
        eq("SKU-1"),
        "vi-VN"
)).thenReturn(Optional.of(product));
```

Inside the same `repository.find(...)` invocation:

- `eq("SKU-1")` is a matcher.
- `"vi-VN"` is a plain literal.

Mockito needs a corresponding matcher for **all arguments of that invocation** once a matcher is used in any position. Therefore, writing it as above is invalid and may throw `InvalidUseOfMatchersException`.

Fix by using `eq` for the remaining argument:

```java
when(repository.find(
        eq("SKU-1"),
        eq("vi-VN")
)).thenReturn(Optional.of(product));
```

Or if no matcher is needed, use all literals:

```java
when(repository.find("SKU-1", "vi-VN"))
        .thenReturn(Optional.of(product));
```

**Rule to remember:** in a single mock call used for stubbing or verification, choose **all literals** or **all matchers**. Never mix both forms inside the same invocation.

The error commonly appears in these operations:

- `when(mock.method(...))` or `given(mock.method(...))` during stubbing;
- `verify(mock).method(...)` during verification;
- `doThrow(...).when(mock).voidMethod(...)` when stubbing `void` methods;
- calls with multiple parameters, varargs, or custom matchers.

## 2. Complete Example: Two-Parameter Repository

We use a service looking up products by SKU and locale. The goal is to verify the service passes the right data to the repository.

Java 17 production code:

```java
package training.matchers;

import java.util.Objects;
import java.util.Optional;

record Product(String sku, String name) {}

interface ProductRepository {
    Optional<Product> find(String sku, String locale);
}

public final class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public Optional<Product> find(String rawSku, String locale) {
        if (rawSku == null || rawSku.isBlank()
                || locale == null || locale.isBlank()) {
            throw new IllegalArgumentException("SKU and locale are required");
        }

        return repository.find(rawSku.trim(), locale);
    }
}
```

JUnit Jupiter + Mockito test:

```java
package training.matchers;

import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ProductServiceTest {
    @Mock
    ProductRepository repository;

    private ProductService sut;

    @BeforeEach
    void setUp() {
        sut = new ProductService(repository);
    }

    @Test
    void timSanPhamVoiSkuDaTrim() {
        Product expected = new Product("SKU-1", "Keyboard");

        when(repository.find(eq("SKU-1"), eq("vi-VN")))
                .thenReturn(Optional.of(expected));

        Optional<Product> actual = sut.find(" SKU-1 ", "vi-VN");

        assertEquals(Optional.of(expected), actual);
        verify(repository).find(eq("SKU-1"), eq("vi-VN"));
    }

    @Test
    void localeCoTheLaBatKyChuoiKhongNull() {
        Product expected = new Product("SKU-2", "Mouse");

        when(repository.find(eq("SKU-2"), anyString()))
                .thenReturn(Optional.of(expected));

        assertEquals(
                Optional.of(expected),
                sut.find("SKU-2", "en-US")
        );

        verify(repository).find(eq("SKU-2"), anyString());
    }
}
```

In the first test, both arguments use `eq`. In the second test, one argument uses `eq` and the other uses `anyString`. Both are valid because **every argument position has a matcher**.

Note: `anyString()` does not mean the test ignores all data. It is only appropriate when `locale` genuinely does not need to be locked down by the test. If `locale` is part of the scenario's contract, use `eq("vi-VN")` so the test catches the SUT passing the wrong locale.

## 3. Why Must Matchers Be Used Consistently Within an Invocation?

A Mockito matcher is not a real value passed into the method. Calls like `anyString()`, `eq("SKU-1")`, or `argThat(...)` **register a matching condition for Mockito** while returning a dummy value so Java can finish evaluating the method call expression.

When writing:

```java
when(repository.find(eq("SKU-1"), anyString()))
        .thenReturn(Optional.of(product));
```

Mockito interprets the just-executed invocation as a pattern:

- The first argument must equal `"SKU-1"`.
- The second argument must satisfy the `anyString()` condition.

A plain literal registers no corresponding matcher condition. Mixing matchers and literals causes the number/mapping of registered matchers to mismatch the arguments Mockito is inspecting.

### Matchers Are Not Placeholders to Store in Data Variables

Do not write:

```java
String skuMatcher = eq("SKU-1");
String localeMatcher = anyString();

when(repository.find(skuMatcher, localeMatcher))
        .thenReturn(Optional.of(product));
```

This misunderstands the API. The return value from a matcher is merely a dummy value; the matching condition is registered for the next Mockito invocation via the framework's internal mechanism. Never store a matcher in a variable to use as business data, never pass it into the SUT, and never use it to construct expected objects.

Call matchers **directly inside** the stubbing or verification invocation:

```java
when(repository.find(eq("SKU-1"), anyString()))
        .thenReturn(Optional.of(product));
```

### The Rule Applies Per Invocation, Not Across the Entire Test

You can use literals in one stubbing and matchers in another verification:

```java
when(repository.find("SKU-1", "vi-VN"))
        .thenReturn(Optional.of(product));

// Different invocation: all arguments here use matchers.
verify(repository).find(eq("SKU-1"), anyString());
```

What matters is that **each method call interpreted by Mockito** is consistent. You do not need to convert every Mockito call across the whole test to matchers just because one line used a matcher.

## 4. Common Forms of Invalid Matcher Mixing

| Wrong usage | Why it is wrong | How to fix |
| --- | --- | --- |
| `when(repo.find(eq("SKU-1"), "vi-VN"))` | One matcher + one literal in the same invocation | `when(repo.find(eq("SKU-1"), eq("vi-VN")))` |
| `verify(gateway).send(anyString(), "payload")` | Verification follows the same all-or-none rule | `verify(gateway).send(anyString(), eq("payload"))` |
| `when(port.reserve(anyString(), 2))` | Matcher for SKU, literal for quantity | `when(port.reserve(anyString(), eq(2)))` |
| `doThrow(error).when(port).send(eq("EMAIL"), 3)` | `void` methods still require consistent matchers | `doThrow(error).when(port).send(eq("EMAIL"), eq(3))` |
| `verify(port).record(argThat(x -> x > 0), "AUDIT")` | Custom matcher paired with a literal | `verify(port).record(intThat(x -> x > 0), eq("AUDIT"))` |
| `when(repo.find(any(), "vi-VN"))` | `any()` matcher paired with a literal | `when(repo.find(any(), eq("vi-VN")))` |

Some rows in the table are abbreviated examples assuming methods with matching parameter types. Prefer clear matchers like `eq`, `anyInt`, `isNull` instead of replacing everything with `any()`.

### Using All Literals Is Completely Valid

When a test covers only one concrete case, this is often the easiest to read:

```java
when(repository.find("SKU-1", "vi-VN"))
        .thenReturn(Optional.of(product));

verify(repository).find("SKU-1", "vi-VN");
```

There is no need to wrap every argument in `eq` if you have no reason to use a matcher. Matchers are useful for flexible matching, not a mandatory Mockito requirement.

## 5. Rules Applied to Stubbing and Verification

### 5.1. Stubbing: `when`/`thenReturn`

Wrong:

```java
when(repository.find(eq("SKU-1"), "vi-VN"))
        .thenReturn(Optional.of(product));
```

Right:

```java
when(repository.find(eq("SKU-1"), eq("vi-VN")))
        .thenReturn(Optional.of(product));
```

Or use all literals:

```java
when(repository.find("SKU-1", "vi-VN"))
        .thenReturn(Optional.of(product));
```

### 5.2. Verification: `verify`

Wrong:

```java
verify(gateway).send(anyString(), "WELCOME");
```

Right:

```java
verify(gateway).send(anyString(), eq("WELCOME"));
```

Mockito makes no distinction in matcher rules between stubbing and verification. Both describe a mock invocation.

### 5.3. Stubbing `void` Methods: `doThrow`/`doAnswer`

For `void` methods, use `doThrow`, `doNothing`, or `doAnswer`:

```java
interface NotificationGateway {
    void send(String channel, String payload, int retries);
}

NotificationGateway gateway = mock(NotificationGateway.class);
RuntimeException failure = new RuntimeException("offline");

doThrow(failure).when(gateway).send(
        eq("EMAIL"),
        anyString(),
        eq(2)
);
```

All three arguments use matchers. Returning `void` does not alter the rule. Do not write `when(gateway.send(...))` because Java has no return value to pass to `when`.

## 6. Choosing Suitable Matchers for `null` and Data Types

Some hard-to-diagnose errors arise from matchers that are too broad or incompatible with the parameter type.

### 6.1. `anyString` and `null`

In modern Mockito, `anyString()` matches a non-null `String`. If you need to match `null`, use `isNull()` or a matcher suited to a nullable contract.

Example:

```java
interface ProfileRepository {
    Optional<Profile> findByAlias(String alias);
}

when(repository.findByAlias(isNull()))
        .thenReturn(Optional.empty());

when(repository.findByAlias(anyString()))
        .thenReturn(Optional.of(profile));
```

`any(Class)` also checks the type and does not match `null`. If you need to accept both `null` and values of the right type, Mockito provides `nullable(String.class)` in versions supporting that API.

Do not use `anyString()` assuming the method accepts `null` too. Write a dedicated test for `null` if `null` is permitted or must be rejected.

### 6.2. Primitives: Use Type-Specific Matchers

Suppose a method takes `int`:

```java
interface StockPort {
    boolean reserve(String sku, int quantity);
}
```

Use:

```java
when(stock.reserve(anyString(), anyInt())).thenReturn(true);
```

Avoid:

```java
when(stock.reserve(anyString(), any())).thenReturn(true);
```

Because `any()` is an object matcher whose dummy return value can be `null`; Java must unbox it to `int`, triggering a `NullPointerException` before Mockito processes it as expected. Use `anyInt()`, `intThat(...)`, or `eq(2)` for primitive parameters.

Common primitive matchers:

| Parameter type | Corresponding matcher |
| --- | --- |
| `boolean` | `anyBoolean()` |
| `byte` | `anyByte()` |
| `short` | `anyShort()` |
| `int` | `anyInt()` |
| `long` | `anyLong()` |
| `float` | `anyFloat()` |
| `double` | `anyDouble()` |
| `char` | `anyChar()` |

For primitives, specialized matchers prevent unboxing errors and match the API's exact types.

### 6.3. Explicitly Matching `null`

If the parameter is an object:

```java
when(repository.findByAlias(isNull()))
        .thenReturn(Optional.empty());
```

If you want to match an exact object:

```java
when(repository.findByAlias(eq("alice")))
        .thenReturn(Optional.of(profile));
```

`isNull()` states the intent "the argument must be null"; `eq(value)` states "the argument equals this value". Pick matchers that express the contract rather than using `any()` when the test should guard data.

## 7. Custom Matchers with `argThat` and `intThat`

When matching involves a business rule, `argThat` lets you describe a predicate instead of comparing against a single literal.

For example, accepting only SKUs starting with `SKU-`:

```java
when(repository.find(
        argThat((String sku) ->
                sku != null && sku.startsWith("SKU-")),
        eq("vi-VN")
)).thenReturn(Optional.of(product));
```

Both parameters are matchers. The lambda must handle `null` safely if the parameter type can receive `null`.

For primitives, use specialized matchers:

```java
when(stock.reserve(
        argThat((String sku) -> sku != null && sku.startsWith("SKU-")),
        intThat(quantity -> quantity > 0)
)).thenReturn(true);
```

In this example, `argThat` is used for the `String` parameter and `intThat` for the `int` parameter. Never pass `argThat` for a primitive and let Java unbox a dummy value that may be `null`.

### 7.1. Matchers Should Express Necessary Conditions, Not Hide Bugs

This matcher is too broad if the test needs to protect a specific SKU:

```java
when(repository.find(anyString(), anyString()))
        .thenReturn(Optional.of(product));
```

The SUT could pass the wrong SKU or locale and the test would still receive the same result. Choose:

- `eq("SKU-1")` if the specific SKU is part of the contract;
- `startsWith("SKU-")` or `argThat(...)` if any SKU following a rule is acceptable;
- `anyString()` if that value is genuinely irrelevant to the behavior under test.

Custom matchers should not turn into a complex replica of production logic. If a matcher has many branches, stateful logic, or hard-to-read conditions, consider a captor and asserting fields after the invocation.

## 8. `ArgumentCaptor` Is Also a Matcher

`ArgumentCaptor.capture()` is used inside verification to capture an invocation's argument. It participates in the matcher mechanism, so the all-or-none rule still applies.

Example interface:

```java
interface AuditGateway {
    void record(String eventType, String payload, int priority);
}
```

Wrong verification:

```java
ArgumentCaptor<String> payloadCaptor =
        ArgumentCaptor.forClass(String.class);

verify(audit).record(
        eq("ORDER_CREATED"),
        payloadCaptor.capture(),
        2
);
```

Here `eq` and `capture` are matchers, yet `2` is a literal. Fix:

```java
verify(audit).record(
        eq("ORDER_CREATED"),
        payloadCaptor.capture(),
        eq(2)
);
```

Then use a JUnit assertion:

```java
assertEquals("{\"orderId\":\"ORD-1\"}", payloadCaptor.getValue());
```

**Captor collects the argument; JUnit checks the content.** Do not use matchers as expected data, and do not reach for a captor if `verify(mock).method(expected)` already states the expectation clearly.

### 8.1. Complete Test Example with a Captor

```java
@Test
void ghiAuditDungEventPayloadVaPriority() {
    AuditGateway audit = mock(AuditGateway.class);
    OrderService sut = new OrderService(audit);

    sut.createOrder("ORD-1");

    ArgumentCaptor<String> payloadCaptor =
            ArgumentCaptor.forClass(String.class);

    verify(audit).record(
            eq("ORDER_CREATED"),
            payloadCaptor.capture(),
            eq(2)
    );

    assertEquals(
            "{\"orderId\":\"ORD-1\"}",
            payloadCaptor.getValue()
    );
}
```

This is an illustrative snippet in JUnit Jupiter; `OrderService` must be defined with order creation and corresponding audit call behavior. In real tests, stub other collaborators the service needs and assert outputs/exceptions per contract. The lesson takeaway is that **all parameters in a verification must use matchers once `capture()` is used**.

## 9. Causes Other Than Mixing Literals and Matchers

Not every `InvalidUseOfMatchersException` comes from a line with an obvious literal.

| Cause | Example to avoid | Solution |
| --- | --- | --- |
| Calling matcher outside stubbing/verification | `String sku = anyString();` | Place matchers directly inside `when`/`verify`. |
| Storing matcher in a variable for later use | `String sku = eq("SKU-1");` | Call `eq` directly inside the invocation. |
| Using matchers in JUnit assertions | `assertEquals(anyString(), actual);` | Use expected literals or appropriate assertions. |
| Matcher count mismatches parameter count | `when(port.call(eq("A"), anyInt(), 3))` | Add `eq(3)` or use literals for the whole invocation. |
| Using matchers on normal methods, not mocks | `service.find(anyString())` | Pass real test data into the SUT. |
| Mixing matchers in nested calls | `when(repo.find(eq(prefix + anyString()), eq("vi")))` | Build test values beforehand; matchers belong only in direct mock invocation arguments. |
| Wrong primitive matcher | `port.reserve(anyString(), any())` with `int` quantity | Use `anyInt()` or `intThat(...)`. |
| Wrong static import | Importing matcher from another library or colliding method name | Use explicit static imports from `org.mockito.ArgumentMatchers`. |
| Earlier invocation left an unused matcher behind | Matcher called separately in a helper or broken expression | Locate the nearest matcher call outside `when`/`verify` and remove that usage. |

### 9.1. Nested Calls Are Not the Place for Matchers

Easily confused example:

```java
when(repository.find(
        eq(prefix + anyString()),
        eq("vi-VN")
)).thenReturn(Optional.of(product));
```

`anyString()` is invoked inside Java string concatenation **before** the `repository.find` call finishes. It is not a way to express "a string starting with `prefix`". A matcher's return value is just a dummy value; concatenating it destroys the matching condition's meaning.

Use a custom matcher directly at the argument position:

```java
when(repository.find(
        argThat((String sku) ->
                sku != null && sku.startsWith(prefix)),
        eq("vi-VN")
)).thenReturn(Optional.of(product));
```

Or build a real SKU in the test and use `eq(expectedSku)`.

## 10. Diagnosing from the Error Message and Failure Site

When encountering `InvalidUseOfMatchersException`, do not fix it by changing all literals to `any()`. Inspect sequentially:

1. **Locate the reported Mockito invocation.** Is it a stubbing, verification, or `doThrow` line?
2. **Count the method's direct arguments.** For instance, `find(sku, locale)` has two arguments.
3. **Count the matchers inside that exact invocation.** `eq`, `anyString`, `isNull`, `argThat`, and `capture` are all matchers.
4. If at least one matcher is used, **every remaining argument must also be a matcher**.
5. Check whether the matcher's return type fits the parameter; primitives must use primitive matchers.
6. Search for matchers called outside invocations, such as in local variables, assertions, helpers, or string concatenation.
7. Verify static imports come from Mockito.
8. Re-run just the smallest failing test to confirm the fix before running the related test group.

For example, the message may state that the actual matcher count does not equal the invocation's argument count. Specific numbers depend on the method and Mockito version; use them as hints to find the site, not to fix by guessing.

### Quick Fix Decision Table

| What you want to express | How to write it |
| --- | --- |
| All arguments must be exact | Use all literals or `eq(...)` at every position |
| Some arguments exact, some flexible | Combine `eq(...)` with `any...()`/`argThat(...)` at every position |
| Argument must be null | `isNull()` |
| Any non-null `String` argument | `anyString()` |
| Any primitive `int` argument | `anyInt()` |
| Primitive argument satisfying a condition | `intThat(...)` |
| Want to inspect part of a passed object | `ArgumentCaptor.capture()` then assert |
| No special condition needed | Use literals, no matchers needed |

## 11. How Do Matcher Errors Differ from Other Mockito Errors?

Several exceptions often appear nearby yet have distinct causes:

| Exception / error | What does it usually indicate? | Step to check |
| --- | --- | --- |
| `InvalidUseOfMatchersException` | Inconsistent matcher usage or matcher called in the wrong context | Count matchers and arguments in the invocation; check for matchers outside stubbing/verify. |
| `NullPointerException` when stubbing primitives | Object matcher returned dummy `null`, then Java unboxed to primitive | Replace `any()`/`argThat` with type-specific `anyInt()`/`intThat`. |
| `UnnecessaryStubbingException` | Stub was declared but unused in the test | Delete extra stub or move stub to the test that needs it. |
| `PotentialStubbingProblem` | Actual invocation may not match stubbed arguments under strict stubbing | Check data passed by SUT and matchers. |
| `WantedButNotInvoked` | Verification expected a call that did not happen | Check SUT branches, mock instance, and input conditions. |
| `ArgumentsAreDifferent` | Call occurred yet actual arguments differed from verify expectation | Compare actual values with contract; use captor to inspect objects if needed. |
| `NotAMockException` | Passed a real object into an API accepting only mocks/spies | Verify only Mockito mocks/spies; assert directly on real objects. |

Do not handle everything with `lenient()` or `any()`. Those tools do not fix an invalidly used matcher invocation and can strip tests of their ability to catch bad data passing.

## 12. Static Import Rules and Colliding Method Names

Mockito has many matchers with common names such as `any`, `eq`, `isNull`, `argThat`. Other assertion or matcher libraries also share similar names. If you statically import multiple libraries, the IDE may pick the wrong one or report an ambiguous method call.

In Mockito tests, common imports are:

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.ArgumentMatchers.argThat;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
```

Do not import `any` from Hamcrest and assume it is `ArgumentMatchers.any`. If the codebase has colliding matcher names, qualify explicitly:

```java
org.mockito.ArgumentMatchers.anyString()
```

When reading a stack trace, check the **full package of the matcher** and the test line using it. Identical method names do not mean identical semantics.

## 13. Anti-Pattern: Using Matchers to Make Tests "Pass Easily"

Suppose the service must look up an exact SKU and locale:

```java
when(repository.find(anyString(), anyString()))
        .thenReturn(Optional.of(product));
```

The test can pass even if the SUT passes `"SKU-WRONG"` or `"en-US"`. This is not a matcher syntax error, yet it is **matchers that are too broad for the contract**.

A better approach:

```java
when(repository.find(eq("SKU-1"), eq("vi-VN")))
        .thenReturn(Optional.of(product));

Optional<Product> actual = sut.find(" SKU-1 ", "vi-VN");

assertEquals(Optional.of(product), actual);
verify(repository).find(eq("SKU-1"), eq("vi-VN"));
```

Ask yourself:

- Which values have business meaning and need to be locked down?
- Which values are genuinely irrelevant to the test?
- Can a real object/record be used for value-based comparison?
- Is a captor needed, or is `eq(expected)` sufficient?

Broad matchers have their place, yet they must be an explicit decision rather than a workaround to dodge `InvalidUseOfMatchersException`.

## 14. Self-Check Practice Exercises

### Exercise A — Fix Mixed-Matcher Stubbing

Given:

```java
when(repository.find(eq("SKU-1"), "vi-VN"))
        .thenReturn(Optional.of(product));
```

Fix it in two ways: (1) all literals; (2) all matchers. Explain why the original threw `InvalidUseOfMatchersException`.

### Exercise B — Fix Verification with Matchers

Given:

```java
verify(gateway).send(anyString(), "WELCOME", 2);
```

Rewrite using `eq("WELCOME")` and `eq(2)`. State why the rule applies to verification as well, not just stubbing.

### Exercise C — Primitives and Unboxing

A mock has method `boolean reserve(String sku, int quantity)`. Compare `any()` vs. `anyInt()` for the second parameter. Predict why an object matcher can lead to `NullPointerException` when Java unboxes, then fix using `anyInt()` or `intThat(q -> q > 0)`.

### Exercise D — Is `null` Accepted?

A repository has `findByAlias(String alias)`. Write two separate stubs for `null` and a non-null `String`. Explain why `anyString()` is not a matcher for `null` and when `nullable(String.class)` fits.

### Exercise E — Matcher Outside Invocation

A test writes `String sku = anyString();` and then calls `sut.find(sku)`. Explain why this is not how to pass arbitrary input to an SUT. Replace with real test data like `"SKU-1"` and place `anyString()` inside `when`/`verify` if actually needed.

### Exercise F — `ArgumentCaptor` Is Also a Matcher

Given `verify(audit).record(eq("ORDER_CREATED"), captor.capture(), 2)`. Fix the third argument to use a matcher of the right type. Then assert the captured payload with JUnit.

### Exercise G — Custom Matcher

Write a matcher for a non-null SKU starting with `SKU-`, while `locale` must be exactly `vi-VN`. Ensure both arguments are matchers. State when `eq` is simpler than a custom matcher.

### Exercise H — Reading Stack Traces

A test reports that the matcher count does not match the parameter count. Outline a procedure to locate the relevant invocation, count matchers, and check nested calls, static imports, and primitive types. Do not solve it by replacing every argument with `any()`.

### Guided Answers

- **A:** Use `find("SKU-1", "vi-VN")` or `find(eq("SKU-1"), eq("vi-VN"))`.
- **B:** `send(anyString(), eq("WELCOME"), eq(2))`.
- **C:** `anyInt()`/`intThat(...)` are the right choices for `int`.
- **D:** Use `isNull()` for null and `anyString()` for non-null String; `nullable` if the API/version supports it and the test needs both.
- **E:** Matchers only belong inside stubbing/verification; SUT inputs must be real data.
- **F:** `record(eq("ORDER_CREATED"), captor.capture(), eq(2))`.
- **G:** `argThat((String sku) -> sku != null && sku.startsWith("SKU-"))` paired with `eq("vi-VN")`.
- **H:** Inspect the invocation reported by Mockito, ensuring either all arguments in that invocation use matchers or all use literals.

## 15. Checklist Before Fixing `InvalidUseOfMatchersException`

- [ ] I located the exact Mockito invocation causing the error, not just the last stack trace line.
- [ ] I counted the method's direct arguments.
- [ ] If at least one matcher is present, all remaining arguments in the invocation are also matchers.
- [ ] If no matcher is needed, I used all literals for simplicity.
- [ ] I did not store `any()`/`eq()` in variables to use as test data.
- [ ] I did not call matchers inside JUnit assertions or when passing inputs to the SUT.
- [ ] I checked nested calls and string concatenation so no matcher is accidentally invoked outside the invocation.
- [ ] I used `anyInt`/`intThat` and matching primitive matchers for primitive types.
- [ ] I understand `anyString()`/`any(Class)` do not match `null`; I use `isNull()`/`nullable(...)` when needed.
- [ ] I used `eq(...)` to keep contract-relevant values strict.
- [ ] I remembered `ArgumentCaptor.capture()` is also a matcher.
- [ ] I verified static imports come from the right Mockito package.
- [ ] I did not replace everything with `any()` just to make the test green.
- [ ] I kept output/exception assertions and verified meaningful side effects.
- [ ] I did not use `lenient()` to handle invalid matcher usage.

**Conclusion:** `InvalidUseOfMatchersException` typically appears when matchers are used in the wrong context or mixed with literals inside the same invocation. Remember the **all-or-none rule per mock call**: use all literals, or use matchers for every argument. Place matchers directly inside stubbing/verification, pick proper types for primitives and `null`, treat `ArgumentCaptor` as a matcher when capturing, and assert data with JUnit. Fixing the true cause keeps tests expressing contracts clearly, catching wrong arguments, and avoiding fragility during refactoring.
