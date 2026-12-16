# Varargs, Arrays, and Primitive Types in Behavior Stubbing

> **Java Type Considerations — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> When writing Java unit tests with Mockito, a stub like `when(mock.call(any())).thenReturn(...)` can look simple. However, Java has **varargs** (`String...`, `int...`), **arrays** (`String[]`, `int[]`), **primitive types** (`int`, `boolean`), and **wrappers** (`Integer`, `Boolean`). They directly affect how Java resolves overloads, how Mockito records arguments, whether matchers match, and how stubs return values. This lesson guides choosing the right matchers, `Answer`, and `ArgumentCaptor` so you can test real SUT behavior without coupling tests to parameter representation details.

## 1. Objectives and Problem Map

After this lesson, you should be able to distinguish:

1. `String...` and `String[]` are the **same parameter type at the Java signature level**, yet a call like `send("a", "b")` is packed into an array by the compiler.
2. Matching **one varargs element** differs from matching the **entire varargs array**; element count affects stubbing.
3. Java arrays compare by **reference** when `equals` is called directly; to verify contents, use `Arrays.equals`, JUnit `assertArrayEquals`, or Mockito `aryEq`.
4. `anyInt()` and `intThat(...)` fit `int` parameters; misusing `argThat(...)` with primitives can trigger *unboxing* errors during setup.
5. `int` cannot hold `null`, whereas `Integer`/`Integer[]` can; matchers must reflect the actual contract.
6. When inspecting an array passed by the SUT to a dependency, `ArgumentCaptor<int[]>` or `ArgumentCaptor<String[]>` can be helpful.
7. An `Answer` for varargs requires distinguishing **raw arguments** from **element lists expanded by Mockito**.

The main examples assume **Mockito 5.x**, JUnit Jupiter, and Java 17+. If a project uses an older Mockito version, especially with varargs matchers, verify behavior against the project's pinned version: Mockito's matching of individual varargs elements versus whole arrays improved significantly in Mockito 5.

## 2. How Does Java View Varargs?

The declaration:

```java
interface NotificationPort {
    void send(String orderId, String... recipients);
}
```

permits two invocation styles:

```java
notifications.send("ORD-17", "lan@example.com", "minh@example.com");

String[] recipients = {"lan@example.com", "minh@example.com"};
notifications.send("ORD-17", recipients);
```

At the Java method level, `recipients` has type **`String[]`**. The compiler creates an array for listed arguments or passes an existing array directly into the call. Therefore, the signature:

```java
void send(String orderId, String... recipients);
```

corresponds to a trailing `String[]` parameter in bytecode. Java forbids declaring another overload differing only by `...` vs. `[]`:

```java
// Invalid: duplicate method signatures.
//
// void send(String orderId, String... recipients);
// void send(String orderId, String[] recipients);
```

### Three Call Forms With Distinct Meanings

```java
notifications.send("ORD-17");                      // Empty array.
notifications.send("ORD-17", "a@example.com");     // 1-element array.
notifications.send("ORD-17", "a@example.com", "b@example.com");
// 2-element array.
```

If a method declares `int...`, the mechanism is the same, except the received array is `int[]`, not `Integer[]`:

```java
interface QuantityCalculator {
    int totalUnits(int... quantities);
}

// Equivalent in transmitted data:
calculator.totalUnits(2, 3);
calculator.totalUnits(new int[]{2, 3});
```

From Mockito's perspective, decide whether the test requires **exactly two elements** or **any number of elements in an array**. Never pick a generic matcher and assume those two conditions are equivalent.

## 3. Mockito 5: Matching Elements vs. the Entire Varargs Array

In Mockito 5, you can express intent clearly:

| Syntax (assuming `join(String... parts)`) | Intent in Mockito 5 | Notes |
| --- | --- | --- |
| `join()` | Call with zero varargs elements. | An empty array. |
| `join(anyString())` | Call with **one** non-null `String` element. | Does not mean "any number of elements." |
| `join(anyString(), anyString())` | Call with **two** non-null `String` elements. | Number of matchers matches element count. |
| `join(any(String[].class))` | Matches the **entire `String[]` array**. | Applies across varying lengths, excluding a `null` array. |
| `join(aryEq(new String[]{"A", "B"}))` | Array contents equal `A` and `B` in order. | Expresses element-wise array equality. |
| `join((String[]) isNull())` | The varargs array reference itself is `null`. | Distinct from an array containing a `null` element. |

For a method with a parameter preceding varargs:

```java
interface MessageGateway {
    void publish(String topic, String... tags);
}
```

explicitly stubbing for **two tags**:

```java
doNothing().when(gateway)
        .publish(eq("orders"), anyString(), anyString());
```

And stubbing by **whole tag array**:

```java
doNothing().when(gateway)
        .publish(eq("orders"), any(String[].class));
```

Here `doNothing` simply illustrates matcher placement. On a **regular mock**, an unstubbed `void` method already does nothing by default, so **you do not need `doNothing` just to make the call safe**. To check SUT calls, use `verify`; to simulate exceptions, use `doThrow`.

**Matcher rule:** within a single Mockito invocation, if you use a matcher for one parameter, use matchers for all remaining parameters. Thus:

```java
// WRONG: "orders" is a literal while tags uses a matcher.
// verify(gateway).publish("orders", any(String[].class));

// RIGHT:
verify(gateway).publish(eq("orders"), any(String[].class));
```

### Why Is `any()` Too Easy to Misunderstand?

`any()` is a generic matcher and easily creates ambiguity in varargs/overloaded calls. In Mockito 5, prefer **typed matchers that express exact intent**:

- `anyString()` when matching each `String` element.
- `anyInt()` when matching each `int` element.
- `any(String[].class)` or `any(int[].class)` when matching the **whole array**.
- `aryEq(...)` when matching **specific array contents**.

When a test enforces a specific length, avoid using a broad whole-array matcher that would hide wrong element counts.

## 4. Java Arrays: Content Equality vs. Same Object Identity

Arrays are **objects** in Java, yet an array's default `equals` does not compare elements. For example:

```java
int[] expected = {2, 3};
int[] actual = {2, 3};

assertNotSame(expected, actual);
assertFalse(expected.equals(actual)); // Arrays use identity equality.
assertArrayEquals(expected, actual);  // JUnit: contents are equal.
```

In production, code may allocate a new array whose contents are still correct. If the test only cares about data, do not require the exact same instance.

### Mockito `aryEq(...)` and `same(...)`

`org.mockito.AdditionalMatchers.aryEq(...)` expresses equality by **array contents**:

```java
import static org.mockito.AdditionalMatchers.aryEq;

when(calculator.totalUnits(aryEq(new int[]{2, 3})))
        .thenReturn(5);
```

This differs from:

```java
int[] original = {2, 3};

when(calculator.totalUnits(same(original)))
        .thenReturn(5);
```

In the second snippet, `same(original)` matches only if the **exact same `int[]` instance** is passed to the mock. A fresh array `new int[]{2, 3}` with identical contents will not match `same`. For quantity calculations, array identity is rarely a business requirement; `aryEq` or `ArgumentCaptor` usually reflects intent better.

Mockito also has array-aware handling in certain comparisons with `eq(...)`, but `aryEq(...)` is clearer and more readable when the intent is **an array with matching elements**.

### Choosing the Right Level of Comparison

| Value Kind | Java/JUnit | Mockito Verification |
| --- | --- | --- |
| Two `int[]` or `String[]` with equal elements | `assertArrayEquals(a, b)` | `aryEq(expectedArray)` |
| Two arrays are the same reference | `assertSame(a, b)` | `same(originalArray)` |
| Two `int` values equal | `assertEquals(3, n)` | `eq(3)` or literal `3` |
| Two `Integer` values equal | `assertEquals(a, b)` | `eq(expectedInteger)` |
| A varargs sequence with a specific element count | `assertEquals(length, arr.length)` | Per-element matchers or captor then assert length |

For multi-dimensional arrays, note that `Arrays.equals` performs **single-level element comparison**. If array elements are themselves arrays, `Arrays.deepEquals` or an appropriate framework deep check fits better. Choose the comparison matching the contract instead of assuming all arrays share one equality behavior.

## 5. How Do Primitives and Wrappers Affect Stubbing?

In Java:

- `int`, `long`, `boolean`, `double`, etc. are **primitives** and cannot hold `null`.
- `Integer`, `Long`, `Boolean`, `Double`, etc. are **reference wrappers** and can hold `null`.
- Java performs automatic *boxing* (`int` → `Integer`) and *unboxing* (`Integer` → `int`), but unboxing `null` throws `NullPointerException`.

Example interface:

```java
interface PriceCatalog {
    int unitPrice(int priority);
    Integer optionalPrice(Integer customerLevel);
}
```

Safe primitive stubbing:

```java
when(prices.unitPrice(anyInt())).thenReturn(125);
when(prices.unitPrice(eq(2))).thenReturn(200);
```

`anyInt()` matches `int` parameters; `eq(2)` registers equality to 2. They return placeholder values during Mockito expression construction in a primitive-compatible way, avoiding unboxing a `null` placeholder from a generic matcher.

### Pitfall: `argThat` on Primitive `int`

A common mistake:

```java
// RISK: argThat(...) returns a reference placeholder;
// passing it to unitPrice(int) forces Java to unbox it.
// If the placeholder is null, setup can throw NullPointerException.
//
// when(prices.unitPrice(argThat(n -> n > 0)))
//         .thenReturn(125);
```

Replace it with the primitive-specific matcher:

```java
import static org.mockito.ArgumentMatchers.intThat;

when(prices.unitPrice(intThat(priority -> priority > 0)))
        .thenReturn(125);
```

`intThat` evaluates an `Integer` predicate internally while **returning an `int`-typed placeholder** compatible with the Java call. Other primitive types also have dedicated matchers such as `longThat`, `doubleThat`, and `booleanThat` in `ArgumentMatchers` when custom predicates are needed.

**Do not work around it by casting `(int) argThat(...)`:** that still unboxes a reference and can throw during setup. Use the matching primitive matcher to express the exact intent.

### Wrapper `Integer` and `null`

For `optionalPrice(Integer customerLevel)`, `null` can be a meaningful value:

```java
when(prices.optionalPrice(isNull()))
        .thenReturn(null);

when(prices.optionalPrice(eq(3)))
        .thenReturn(125);
```

Here, `optionalPrice` returns `Integer`, so returning `null` is valid. To match **any non-null `Integer`**, you can use `anyInt()` or `any(Integer.class)` as appropriate; to match `null` as well, use `nullable(Integer.class)`, `isNull()`, or a custom matcher with clear rules.

**Distinction:** if a method returns primitive `int`, stubbing `thenReturn(null)` violates the primitive return contract. Mockito cannot turn `null` into a valid `int` return value; never rely on autoboxing to rescue that case.

### Default Values Do Not Replace Assertions

An unstubbed mock for `int total()` normally returns `0` as its default answer; `boolean allowed()` normally returns `false`. Receiving `0` in a test **does not prove the sum logic ran properly**: the SUT may simply have called a mock with no matching stub.

Example:

```java
int result = calculator.totalUnits(1, 2);

// If unstubbed, result may default to 0.
// Do not infer that 1 + 2 was computed properly.
```

Stub an expected response, invoke the **real SUT**, and assert the SUT's output so tests never end up verifying Mockito's default values.

## 6. Complete JUnit 5 + Mockito Example: Varargs, Primitive Arrays, and Captor

Below is a self-contained test file using JUnit Jupiter, Mockito 5, and Java 17+. The SUT `BatchService` performs three tasks:

- Validates quote requests.
- Computes totals via a `PricingPort` and a `QuantityPort` using `int...`.
- Sends recipient lists via `NotificationPort` using `String...`.

We stub using `aryEq`, primitive matchers, and `any(int[].class)`, and use `ArgumentCaptor<String[]>` to inspect the full email list.

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.AdditionalMatchers.aryEq;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.intThat;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.util.Arrays;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BatchServiceTest {

    interface PricingPort {
        int unitPrice(int priority);
    }

    interface QuantityPort {
        int totalUnits(int... quantities);
    }

    interface NotificationPort {
        void send(String batchId, String... emails);
    }

    static final class BatchService {
        private final PricingPort pricing;
        private final QuantityPort quantities;
        private final NotificationPort notifications;

        BatchService(PricingPort pricing, QuantityPort quantities,
                     NotificationPort notifications) {
            this.pricing = pricing;
            this.quantities = quantities;
            this.notifications = notifications;
        }

        int quote(int priority, int... orderedUnits) {
            if (priority <= 0 || orderedUnits == null
                    || orderedUnits.length == 0) {
                throw new IllegalArgumentException("invalid batch");
            }
            for (int units : orderedUnits) {
                if (units <= 0) {
                    throw new IllegalArgumentException("invalid batch");
                }
            }

            int price = pricing.unitPrice(priority);
            int totalUnits = quantities.totalUnits(orderedUnits);
            return Math.multiplyExact(price, totalUnits);
        }

        void announce(String batchId, String... emails) {
            if (batchId == null || batchId.isBlank()
                    || emails == null) {
                throw new IllegalArgumentException("invalid recipients");
            }
            notifications.send(batchId, emails);
        }
    }

    @Mock PricingPort pricing;
    @Mock QuantityPort quantities;
    @Mock NotificationPort notifications;

    private BatchService sut;

    @BeforeEach
    void setUp() {
        sut = new BatchService(pricing, quantities, notifications);
    }

    @Test
    void aryEq_chon_dung_mang_int_trong_stubbing() {
        when(pricing.unitPrice(eq(2))).thenReturn(125);
        when(quantities.totalUnits(aryEq(new int[]{2, 3})))
                .thenReturn(5);

        int totalPrice = sut.quote(2, 2, 3);

        assertEquals(625, totalPrice);
        verify(quantities).totalUnits(aryEq(new int[]{2, 3}));
        verify(pricing).unitPrice(2);
    }

    @Test
    void anyInt_cho_hai_phan_tu_varargs() {
        when(pricing.unitPrice(1)).thenReturn(10);
        when(quantities.totalUnits(anyInt(), anyInt()))
                .thenReturn(7);

        int totalPrice = sut.quote(1, 3, 4);

        assertEquals(70, totalPrice);
        verify(quantities).totalUnits(anyInt(), anyInt());
    }

    @Test
    void intThat_va_Answer_xu_ly_mang_int_bat_ky_do_dai() {
        when(pricing.unitPrice(intThat(n -> n > 0)))
                .thenReturn(40);

        when(quantities.totalUnits(any(int[].class)))
                .thenAnswer(invocation -> {
                    // Raw argument of int... is an int[].
                    int[] values =
                            (int[]) invocation.getRawArguments()[0];
                    return Arrays.stream(values).sum();
                });

        int first = sut.quote(1, 1, 2);
        int second = sut.quote(3, 1, 2, 3);

        assertEquals(120, first);
        assertEquals(240, second);
        verify(quantities, times(2))
                .totalUnits(any(int[].class));
    }

    @Test
    void captor_thu_toan_bo_mang_email() {
        sut.announce("BATCH-17",
                "lan@example.com", "minh@example.com");

        ArgumentCaptor<String[]> emails =
                ArgumentCaptor.forClass(String[].class);

        verify(notifications).send(eq("BATCH-17"),
                emails.capture());

        assertArrayEquals(
                new String[]{"lan@example.com", "minh@example.com"},
                emails.getValue());
    }

    @Test
    void varargs_rong_la_mang_khong_co_phan_tu() {
        sut.announce("BATCH-18");

        verify(notifications)
                .send(eq("BATCH-18"), aryEq(new String[0]));
    }

    @Test
    void mang_null_bi_chan_truoc_khi_goi_phu_thuoc() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.quote(1, (int[]) null)
        );

        assertEquals("invalid batch", error.getMessage());
        verifyNoInteractions(pricing, quantities);
    }
}
```

### What the Tests Prove

| Test | Technique | Protected Contract |
| --- | --- | --- |
| `aryEq_chon_dung_mang_int_trong_stubbing` | `aryEq(new int[]{2, 3})` | SUT passes exact quantities; calculated quote is `625`. |
| `anyInt_cho_hai_phan_tu_varargs` | `anyInt(), anyInt()` | Mock receives a call with exactly two primitive elements. |
| `intThat_va_Answer_xu_ly_mang_int_bat_ky_do_dai` | `intThat`, `any(int[].class)`, `getRawArguments()` | SUT calculates accurately as element counts vary. |
| `captor_thu_toan_bo_mang_email` | `ArgumentCaptor<String[]>` | SUT sends both addresses in order. |
| `varargs_rong_la_mang_khong_co_phan_tu` | `aryEq(new String[0])` | Empty varargs call is forwarded properly. |
| `mang_null_bi_chan_truoc_khi_goi_phu_thuoc` | `assertThrows` + `verifyNoInteractions` | No dependencies called when input array is invalid. |

These tests use **mocks for dependency boundaries**; `BatchService` is the real SUT. Mockito records `void send(...)` calls without needing `doNothing()`. Before verifying array details, tests assert **business outcomes** in the quote scenarios.

Note that `Math.multiplyExact` throws `ArithmeticException` on `int` overflow; this is deliberate in the sample code. If the business domain requires large sums or decimal precision, use `long` or `BigDecimal` per the contract rather than forcing everything into primitive `int`.

## 7. `Answer` and `getRawArguments()`: Why Be Careful With Varargs?

A common error when reading `InvocationOnMock` arguments is confusing the **raw varargs array** with **elements expanded by Mockito**.

For:

```java
int totalUnits(int... quantities);
```

Java passes one raw argument of type `int[]`. Mockito provides `invocation.getRawArguments()` to retrieve arguments **in raw form**; for varargs, the trailing element is the array.

```java
when(quantities.totalUnits(any(int[].class)))
        .thenAnswer(invocation -> {
            Object[] raw = invocation.getRawArguments();
            int[] values = (int[]) raw[0];
            return Arrays.stream(values).sum();
        });
```

Conversely, `invocation.getArguments()` exposes parameters as processed by Mockito; for varargs, elements may be **expanded** into the argument list. Therefore, do not blindly write:

```java
// Unsafe to assume getArgument(0) is always int[]:
//
// int[] values = invocation.getArgument(0, int[].class);
```

This can fail when Mockito expands varargs elements and position 0 holds the first boxed `Integer` rather than `int[]`. When logic genuinely operates on the **whole array**, `getRawArguments()` is clearer.

### When a Regular Argument Precedes Varargs

With:

```java
interface AlertPort {
    String join(String topic, String... tags);
}
```

the raw argument indices are `String topic` at index 0 and `String[] tags` at index 1:

```java
when(alertPort.join(eq("orders"), any(String[].class)))
        .thenAnswer(invocation -> {
            String topic =
                    (String) invocation.getRawArguments()[0];
            String[] tags =
                    (String[]) invocation.getRawArguments()[1];

            return topic + ":" + String.join(",", tags);
        });
```

This demonstrates dynamic stubbing on a mock; real business tests should call an SUT using `alertPort` and assert the SUT's result. Avoid `Answer` if returning a fixed string suffices. For complex list-processing rules, a small fake with clear data is often easier to maintain than a long callback.

## 8. `null`: A `null` Array Differs From an Array Containing `null`

Java allows two distinct calls:

```java
// The varargs array reference is null.
notifications.send("BATCH-20", (String[]) null);

// 1-element array whose sole element is null.
notifications.send("BATCH-20", (String) null);
```

Inside the method:

| Call | `recipients` Value | `recipients.length` |
| --- | --- | --- |
| `send("BATCH-20")` | Empty array | `0` |
| `send("BATCH-20", (String[]) null)` | `null` | Unreadable; throws NPE. |
| `send("BATCH-20", (String) null)` | 1-element array `{null}` | `1` |
| `send("BATCH-20", new String[]{null, "a"})` | 2-element array | `2` |

Writing `notifications.send("BATCH-20", null)` without a cast can be interpreted by Java as passing a `null` varargs array directly and trigger an imprecise varargs call compiler warning. Cast explicitly to `(String[]) null` or `(String) null` to **express the exact scenario**.

### Matchers and Null Arrays

In Mockito 5, `any(String[].class)` checks type and **does not match a `null` array**. To stub or verify a *null array* call:

```java
verify(notifications).send(
        eq("BATCH-20"), (String[]) isNull());
```

To verify *one null element*, use a typed element matcher like `(String) isNull()`, or a captor to distinguish the two cases:

```java
ArgumentCaptor<String[]> captor =
        ArgumentCaptor.forClass(String[].class);

verify(notifications).send(eq("BATCH-20"), captor.capture());

String[] actual = captor.getValue();
assertEquals(1, actual.length);
assertEquals(null, actual[0]);
```

This snippet illustrates a case where an SUT explicitly sends a single `null` element; it does not apply to `BatchService.announce` in the main example unless the SUT produces that state. When a contract forbids `null` emails, assert **input validation rejection** and verify no notification is sent, rather than proving Mockito accepts `null`.

### Primitive Arrays Cannot Contain `null` Elements

`int[] quantities = new int[]{1, 2}` holds only integers; `quantities[0] = null` does not compile. By contrast:

```java
Integer[] quantities = {1, null, 3};
```

is valid. If a system uses `Integer...`, validate both the **array reference** and **each element** when `null` is forbidden. `anyInt()` matches non-null `int`/`Integer` elements and does not imply wrapper arrays containing `null` will match.

## 9. Overloads and Boxing: Mockito Does Not Override Compiler Resolution

When an interface defines overloads:

```java
interface PriorityGateway {
    String describe(int code);
    String describe(Integer code);
}
```

Java selects the overload at **compile time**, before Mockito performs stubbing. Matchers must carry clear types:

```java
PriorityGateway gateway = mock(PriorityGateway.class);

// Selects overload describe(int):
when(gateway.describe(anyInt())).thenReturn("primitive");

// Selects overload describe(Integer):
when(gateway.describe(any(Integer.class))).thenReturn("wrapper");
```

The first uses an `int`-typed matcher; the second uses an `Integer`-typed matcher. With complex overloads, generic `any()` or an uncast `null` can cause Java to pick an unexpected overload or fail to resolve ambiguity.

**A matcher configured on one overload does not automatically apply to another overload.** Read the full parameter types carefully, not just the method name.

### Handling Wrapper `null` Parameters

`describe(Integer)` can be invoked with `null`, whereas `describe(int)` cannot. To stub the wrapper overload unambiguously:

```java
when(gateway.describe((Integer) isNull()))
        .thenReturn("missing");
```

The cast ensures Java selects the `Integer` overload. Conversely, using `anyInt()` on a wrapper parameter does not cover `null`. To accept both `null` and valid `Integer` values, use `nullable(Integer.class)` on the right overload.

### Varargs Overloads Easily Cause Ambiguity

If an API declares both `send(String...)` and `send(int...)`, a zero-argument call `send()` can be **ambiguous** to the compiler. Mockito cannot work around that compile error; invoke with a typed array:

```java
// Disambiguate overloads via typed array arguments:
gateway.send(new String[0]);
gateway.send(new int[0]);
```

This illustrates a hypothetical interface with both overloads. Whenever you can redesign the API, distinct method names or separate DTOs are far clearer than multiple varargs overloads that complicate unit tests.

## 10. `aryEq`, `eq`, `same`, and `argThat` Matchers for Arrays

Four checks with differing strictness:

```java
int[] expected = {2, 3};

// Array contents match, without requiring same instance:
verify(calculator).totalUnits(aryEq(expected));

// Must be the exact expected object:
verify(calculator).totalUnits(same(expected));

// Custom predicate: element sum equals 5:
verify(calculator).totalUnits(
        argThat((int[] a) ->
                a != null && Arrays.stream(a).sum() == 5)
);
```

Here, `argThat` receives the **`int[]` array as an object**, not a single primitive `int`; thus there is no unboxing pitfall like with `int` parameters. However, a sum-equals-5 predicate also accepts `{5}` or `{1, 4}`; it **does not** enforce a two-element array. When length matters to the contract, add `a.length == 2` or use `aryEq`.

Use these snippets in tests where the SUT has genuinely called `calculator`. Not all listed matchers should be used together on a single invocation; they are **alternatives** depending on the contract.

### In Varargs Stubbing, Length Changes Matching

Suppose:

```java
when(calculator.totalUnits(anyInt(), anyInt()))
        .thenReturn(5);
```

This stub targets **two `int` elements** in a varargs call. If the SUT changes to pass three elements, this stub no longer matches. If you simply need "any array sent" regardless of length, use `any(int[].class)` with an appropriate response.

Conversely, `any(int[].class)` can be overly permissive: tests still pass if the SUT accidentally drops a quantity. Avoid picking matchers for convenience; pick them based on the **business condition being verified**.

## 11. Array Captors and Mutable References

To inspect the actual data sent by the SUT, use a captor:

```java
ArgumentCaptor<int[]> quantities =
        ArgumentCaptor.forClass(int[].class);

verify(calculator).totalUnits(quantities.capture());

assertArrayEquals(new int[]{2, 3}, quantities.getValue());
```

In Mockito 5, an array-typed captor cleanly represents capturing the **entire varargs array**. Across multiple calls:

```java
verify(calculator, times(2)).totalUnits(quantities.capture());

List<int[]> calls = quantities.getAllValues();
assertArrayEquals(new int[]{2, 3}, calls.get(0));
assertArrayEquals(new int[]{1, 1, 1}, calls.get(1));
```

This requires `java.util.List` and assumes the SUT called the method twice with those exact arrays. `getAllValues()` returns arguments from verified invocations; do not confuse it with a global history of all Java calls.

### Captors Do Not Auto-Clone Arrays

Java arrays are **mutable**. `ArgumentCaptor<int[]>` stores the array reference; if the SUT mutates that array **after calling the mock**, `getValue()` may show the modified data rather than a call-time snapshot.

```java
int[] values = {2, 3};
calculator.totalUnits(values);
values[0] = 99;

// The captor holds the reference to values without deep-copying.
// Subsequent assertions may observe {99, 3}.
```

If you need a snapshot at invocation time, use a simple fake or an `Answer` that clones the array upon receipt:

```java
List<int[]> snapshots = new ArrayList<>();

when(calculator.totalUnits(any(int[].class)))
        .thenAnswer(invocation -> {
            int[] source =
                    (int[]) invocation.getRawArguments()[0];
            snapshots.add(source.clone());
            return Arrays.stream(source).sum();
        });
```

`source.clone()` creates an independent copy for a **1D primitive array**; for object arrays holding mutable elements, `clone()` produces only a **shallow** copy of references. `Answer` fits small snapshot needs; when maintaining state across multiple methods, an explicit fake is easier to maintain.

## 12. An Often-Overlooked Pitfall: Records Containing Arrays

A Java `record` generates `equals` over its components, yet if a component is an **array**, default array comparison remains reference-based:

```java
record BatchRequest(String id, int[] quantities) { }

BatchRequest a =
        new BatchRequest("BATCH-1", new int[]{2, 3});
BatchRequest b =
        new BatchRequest("BATCH-1", new int[]{2, 3});

assertNotEquals(a, b); // Two distinct array references.
assertArrayEquals(a.quantities(), b.quantities());
```

Never assume two records holding arrays with equal elements are automatically `equals`. When tests receive a record containing an array, assert array components with `assertArrayEquals` or design a value object with contract-appropriate equality.

Moreover, having an `int[]` component in a record **does not make the array immutable**. `quantities()` returns the array reference; callers can still mutate elements. If true immutability is required, defensively copy on construction/access or use an immutable data structure.

In Mockito, `eq(new BatchRequest(...))` with two instances holding newly allocated arrays can fail to match merely because array references differ, even when array contents are identical. `ArgumentCaptor<BatchRequest>` paired with `assertArrayEquals` on the component expresses intent more reliably.

## 13. Primitive Arrays, Generic Types, and `null`

### `int[]` and `Integer[]` Are Not Interchangeable

```java
int[] primitives = {1, 2, 3};
Integer[] wrappers = {1, 2, 3};
```

These are distinct array types. Java **does not auto-box an entire array** from `int[]` to `Integer[]`. Hence:

```java
// If the method declares int...:
// calculator.totalUnits(wrappers); // Does not compile.
calculator.totalUnits(primitives);   // Valid.
```

To convert, transform elements individually, e.g., via streams when appropriate. Better yet, standardize dependency port types according to business requirements.

### Typed Array Matchers

`any(int[].class)` matches whole `int[]`; `any(Integer[].class)` matches `Integer[]`. They are not the same matcher. For object arrays like `String[]`, `any(Object[].class)` may be broader than intended; prefer specific types for readability and to avoid masking wrong-type calls.

### Generic Collections Differ From Arrays

If a dependency declares `List<Integer> quantities`, do not use `aryEq`: a `List` is not an array. Use `eq(expectedList)` or `argThat(list -> ...)`; when inspecting lists produced by the SUT, use a captor and assert according to `List.equals`.

Choosing `int[]`, `Integer[]`, or `List<Integer>` is an API design decision, not merely Mockito syntax. Each choice affects nullability, mutability of length, and equality semantics.

## 14. When to Use a Fake Instead of Chaining Array Stubs?

If a batch-processing mock must remember multiple additions/deletions/updates and respond based on state, stacking `thenAnswer` callbacks creates hard-to-read test setup. An in-memory fake fits well when the dependency's responsibility is **simple data storage**.

Example:

```java
interface BatchStore {
    void save(String batchId, int[] quantities);
    int[] load(String batchId);
}

final class InMemoryBatchStore implements BatchStore {
    private final Map<String, int[]> batches = new HashMap<>();

    @Override
    public void save(String batchId, int[] quantities) {
        batches.put(batchId, quantities.clone());
    }

    @Override
    public int[] load(String batchId) {
        int[] saved = batches.get(batchId);
        return saved == null ? null : saved.clone();
    }
}
```

The snippet requires `java.util.Map` and `java.util.HashMap`. The fake proactively clones arrays on both **write** and **read**, preventing tests from mutating stored data through leaked references. Instantiate a fresh fake per test so state never leaks.

A fake does not guarantee multithreaded synchronization or database transactions. When those properties are contractual, write appropriate integration/contract tests. For dependencies returning a fixed value or simple `void` calls, Mockito mocks with `thenReturn`/`verify` remain more concise.

## 15. Common Misconceptions That Break Tests

| Misconception | Why It Is Wrong | Better Approach |
| --- | --- | --- |
| "`anyString()` in varargs matches any number of strings." | Mockito 5 distinguishes per-element matchers from whole-array matchers. | `any(String[].class)` for the whole array; `anyString()` per element. |
| "Arrays compare contents if you call `array.equals(other)`." | Java arrays inherit `Object.equals` by reference. | `assertArrayEquals`, `Arrays.equals`, or `aryEq`. |
| "`same(new int[]{2,3})` equals `aryEq(...)`." | `same` requires the exact same array instance. | Use `aryEq` when the contract is about data. |
| "`argThat(n -> n > 0)` is always safe for `int` parameters." | Generic matcher placeholder may be `null` and fail on unboxing. | Use `intThat(n -> n > 0)`. |
| "`anyInt()` matches `null` for `Integer`." | Primitive matchers do not cover `null`. | Use `isNull`/`nullable(Integer.class)` if `null` is allowed. |
| "You can pass `Integer[]` to a method taking `int...`." | Java does not auto-box entire arrays. | Pass `int[]` or convert elements explicitly. |
| "A captor always stores a snapshot of an array at call time." | Captor stores the reference to the mutable array. | Explicitly clone in a fake/Answer or design immutable DTOs. |
| "`getArgument(0)` is always `int[]` for `int...`." | Mockito may expand varargs in invocation arguments. | Use `getRawArguments()` to access the raw array. |
| "`thenReturn(null)` is valid for a method returning `int`." | `int` cannot hold `null`. | Return a valid primitive value or stub an exception per contract. |
| "Mockito picks overloads based on matchers at runtime." | Java resolves overloads at compile time. | Use typed matchers or explicit casts. |
| "A record with `int[]` compares equal by contents automatically." | Array components compare by reference. | Assert arrays with `assertArrayEquals`. |
| "Need to verify every array allocation or helper call." | Couples tests to SUT internals. | Assert outcomes and verify significant boundary interactions. |

## 16. Workflow for Selecting Matchers for Java Types

```mermaid
flowchart TD
    A[Read dependency method signature] --> B{Argument type?}
    B -->|int, long, boolean...| C[Primitive matchers: anyInt, intThat, eq...]
    B -->|String, Integer...| D[Check null, boxing, overloads]
    B -->|int[], String[]| E{Is it varargs?}
    E -->|Yes, per-element needed| F[Per-element matchers]
    E -->|Yes, whole-array needed| G[any array class / aryEq / array captor]
    E -->|No| G
    C --> H[Stub dependency, run real SUT]
    D --> H
    F --> H
    G --> H
    H --> I[Assert outcomes and state]
    I --> J[Verify contractual side effects, avoid extra interactions]
```

Checklist to apply in unit tests:

1. **Read the exact signature**, especially `...` positions and overloads.
2. **Identify the element-count contract**: zero, one, exactly N, or arbitrary length.
3. **Use clearly typed matchers**: `anyInt`/`intThat` for primitives, `any(int[].class)` for whole arrays, `aryEq` for contents.
4. **Make `null` rules explicit**: a null array, a null element, and a null wrapper are three distinct cases.
5. **Never mix literals and matchers** in the same Mockito call.
6. **Keep the SUT real** and isolate dependencies via mocks/stubs/fakes based on responsibility.
7. **Prioritize business behavior assertions**: totals, returned data, state.
8. **Verify meaningful boundaries**: require sending the right array on valid batches, and sending nothing when validation fails.
9. **Use captors when inspecting actual arrays**, remembering mutable references are not snapshots.
10. **Avoid overly broad stubs** or `lenient()` to hide mismatches between what the SUT sends and what the test expects.

### Strict Stubbing and Runtime-Only Errors

With `MockitoExtension` in strict stubbing mode, if a stub is never matched because of a **varargs matcher length mismatch**, you may encounter `UnnecessaryStubbingException` or an argument mismatch report depending on the scenario. Do not turn off strictness just to make tests "green." Instead, verify:

- Did the SUT actually invoke the injected mock?
- Did the stub use **per-element** matchers while the SUT sent a different count?
- Are `int[]`, `Integer[]`, or a `null` array being confused?
- Did Java resolve a different overload than expected?
- Was an array argument mutated after being passed, causing verification to fail?

Fixing the setup and matchers to match the contract is far better than reaching for `reset` or blanket `lenient()`.

## 17. Self-Check Questions

**1. For `send(String... emails)`, are `send()` and `send("a@example.com")` identical?**  
No. The first passes an empty array; the second passes a one-element array. In Mockito 5, per-element matchers must match the exact element count.

**2. To stub `total(int... values)` for any array length, should you pick `anyInt()` or `any(int[].class)`?**  
`any(int[].class)` expresses matching the **entire `int[]` array**. `anyInt()` matches a single `int` element.

**3. Why can `verify(mock).save(same(new int[]{2,3}))` fail even when the SUT sends `{2,3}`?**  
Because `same` checks **instance identity**, not contents. Use `aryEq(new int[]{2,3})` when the intent is comparing elements.

**4. What is the risk of using `argThat(n -> n > 0)` for an `int` parameter?**  
The generic matcher returns a reference placeholder that can be `null`, causing Java to unbox it to `int` and throw NPE during setup. Use `intThat(n -> n > 0)`.

**5. If a method returns `int`, can you call `thenReturn(null)`?**  
Not under the return-type contract. Stubbing must return a valid `int` value or simulate an appropriate exception per contract.

**6. How do `send((String[]) null)` and `send((String) null)` differ?**  
The first passes a **null array**; the second passes a **one-element array containing null**. Explicit casts clarify intent to Java.

**7. Why should an `Answer` reading a varargs array usually call `getRawArguments()`?**  
Because `getArguments()` may expose varargs as expanded individual elements; `getRawArguments()` preserves the array at the trailing raw parameter slot.

**8. Does `ArgumentCaptor<int[]>` guarantee the captured array cannot change later?**  
No. It holds a reference to the array, so if a call-time snapshot is needed, clone intentionally in a fake or `Answer`.

**9. Can you pass `Integer[]` to `sum(int... xs)`?**  
Not directly. Java does not auto-convert an entire wrapper array into a primitive array.

**10. Are two distinct `record Batch(int[] quantities)` instances with identical array contents automatically `equals`?**  
Not by default; array components compare by reference. When comparing contents, use `assertArrayEquals` on the component.

**11. If a test stubs `total(anyInt(), anyInt())` and the SUT starts passing three quantities, how should you fix it?**  
First determine whether three quantities are allowed by the contract. If exactly two are required, keep the matcher and let the test catch the bug; if flexible length is allowed, consider a whole-array matcher or a fake computing the proper sum.

**12. Why should you not merely assert `0` returned from an unstubbed primitive mock?**  
Because that may just be Mockito's default value, proving nothing about the SUT's real calculation. Configure dependencies properly and assert the executed business code's result.

**Conclusion:** With Mockito, **Java types determine much before matchers even run**. `String...` and `int...` are arrays at the signature level; **per-element** matchers differ from **whole-array** matchers; Java arrays need proper content comparison; primitives and wrappers differ around `null` and unboxing. Use `aryEq`, `any(int[].class)`, `intThat`, and captors/`Answer` with clear intent, assert the outcomes of the **real SUT**, and verify only genuinely important external boundary interactions.
