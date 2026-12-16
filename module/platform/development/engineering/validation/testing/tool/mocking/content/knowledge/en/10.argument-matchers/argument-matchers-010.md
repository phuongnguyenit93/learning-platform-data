# Matching Generics, Overloaded Parameters, and Explicit Casting When Needed

## Learning Objectives

In Mockito, **argument matchers** let you stub and verify interactions by argument properties instead of forcing every call to match a fixed value. Matchers like `any()`, `eq(...)`, and `argThat(...)` look simple, yet when a Java API uses **generics**, **overloaded methods**, or primitive parameters, tests can fail to compile, hit the wrong overload, or miss business bugs.

In the **Argument Matchers** chapter of the test doubles and Mockito module, this lesson helps you:

- Understand that Java selects overloads **at compile time**, while Mockito matches argument values **at runtime**.
- Choose `anyString()`, `anyList()`, `any(Class)`, `eq(...)`, and `argThat(...)` according to the contract.
- Use a **generic type witness** or **explicit cast** when `any()` makes a call ambiguous.
- Recognize **type erasure**, limits of generic matchers, and the difference between `null` and non-null objects.
- Avoid mixing matchers with raw arguments, and avoid `NullPointerException` from unboxing.
- Use `verify` and `ArgumentCaptor` sparingly so tests stay resilient to refactoring.

## 1. Why Can `any()` Cause Compile Errors?

Suppose a service dependency has two methods with the same name taking different parameter types:

```java
interface LabelGateway {
    String normalize(String text);
    String normalize(Long numericId);
    void store(String label);
    void store(java.util.List<String> labels);
}
```

In Java, the compiler decides which overload a call targets based on **the static type of the argument expression**. Mockito has not yet had any chance to participate in selecting that method.

```java
LabelGateway gateway = org.mockito.Mockito.mock(LabelGateway.class);

// Wrong: both String and Long fit the generic expression any();
// Java has no basis to choose a single overload.
// when(gateway.normalize(any())).thenReturn("OK");
```

`ArgumentMatchers.any()` has a generic signature akin to `<T> T any()`. In the expression above, Java can infer `T` as `String` **or** `Long`. Because neither overload is more specific, the compiler reports an error like **"reference to normalize is ambiguous"**.

This is a **compile-time Java method-resolution error**, not a runtime Mockito matcher failure. Specify the target type clearly:

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;

when(gateway.normalize(anyString())).thenReturn("TEXT");
```

Now `anyString()` has return type `String`, so Java selects `normalize(String)`. To target the `Long` overload, use `any(Long.class)`:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

when(gateway.normalize(any(Long.class))).thenReturn("ID");
```

**Pick matchers by contract first:** if the test only needs the exact ID `42L`, `eq(42L)` is clearer than `any(Long.class)`. Broad matchers fit only when any valid ID leads to the same behavior under test.

## 2. Two Layers to Distinguish: Java Types and Mockito Conditions

A call using matchers goes through two phases:

```mermaid
flowchart LR
    A["Test code: gateway.normalize(anyString())"] --> B["Java compiler: selects normalize(String)"]
    B --> C["Mockito: registers matcher for argument"]
    C --> D["SUT runs and calls gateway.normalize(value)"]
    D --> E["Mockito: does value match matcher?"]
    E --> F["Returns stub / records call"]
```

`anyString()` both helps the compiler **pick the `String` signature** and tells Mockito at runtime to match only **non-null strings**. By contrast, an **explicit cast** mainly resolves Java's overload selection; it does not add extra data-validation rules.

For example:

```java
when(gateway.normalize((String) any())).thenReturn("TEXT");
```

This syntax selects `normalize(String)` at compile time. However, `any()` is a very broad matcher that **can match `null` as well**; casting to `String` does not change that behavior. Therefore, when `String` is required to be non-null, `anyString()` usually states the intent much better.

Mockito records matchers through its API calls. The dummy value returned by a matcher so Java can finish evaluating the expression **is not real test input data**. Use matchers only inside `when(...)`, `doReturn(...).when(...)`, `verify(...)`, and supported Mockito entry points; never call `anyString()` to construct business data and pass it to a real object.

## 3. Generic Type Witness: Clarifying Types for Overloads

Java allows specifying generic type arguments right at the method invocation site, known as a **type witness**:

```java
// Selects the String overload, even though the underlying matcher is any().
when(gateway.normalize(
    org.mockito.ArgumentMatchers.<String>any()
)).thenReturn("TEXT");

// Selects the Long overload.
when(gateway.normalize(
    org.mockito.ArgumentMatchers.<Long>any()
)).thenReturn("ID");
```

The `<String>` or `<Long>` annotation guides the **compiler** in inferring the return type of `any()`; it **does not make Mockito enforce generic type checking at runtime**. For simple cases, `anyString()` and `any(Long.class)` are easier to read. A type witness is especially helpful when the argument is a complex generic type lacking a dedicated matcher.

Example of overloads taking a `String` or a list:

```java
interface BatchGateway {
    String accept(String label);
    String accept(java.util.List<String> labels);
}

BatchGateway batch = org.mockito.Mockito.mock(BatchGateway.class);

// Java selects the accept(List<String>) overload.
when(batch.accept(
    org.mockito.ArgumentMatchers.<java.util.List<String>>any()
)).thenReturn("BATCH-OK");
```

When you specifically require a non-null list, a simpler form is:

```java
import static org.mockito.ArgumentMatchers.anyList;

when(batch.accept(anyList())).thenReturn("BATCH-OK");
```

`anyList()` returns `List<T>` at compile time and checks that the argument is a **non-null** `List` at runtime. Meanwhile, `ArgumentMatchers.<List<String>>any()` can match `null`. Choose based on the API's null policy, not merely whether the line compiles.

### Type Erasure: A `List<String>` Matcher Does Not Verify Individual Elements

Java generics undergo **type erasure** at runtime. `anyList()` checks that the object is a `List`, not whether every element is a `String`. Nor does the `<List<String>>any()` type witness add per-element checking.

When list contents are part of the contract, use `eq(List.of(...))`, `argThat(...)`, or `ArgumentCaptor`:

```java
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.verify;
import java.util.List;

batch.accept(List.of("A", "B")); // Records an invocation on the mock.
verify(batch).accept(
    argThat((List<String> labels) ->
        labels != null && labels.equals(List.of("A", "B")))
);
```

Here the lambda specifies parameter type `List<String>`, so Java selects `accept(List<String>)`. Mockito evaluates **list contents** to decide the match instead of accepting any arbitrary `List`.

Java also **forbids** a class from overloading `save(List<String>)` and `save(List<Integer>)` when the other parameters are identical: after erasure both become `save(List)`, causing a *name clash* compile error. Matchers cannot fix a pair of signatures that is invalid in Java; use distinct method names or meaningful wrapper types.

## 4. When Is Explicit Casting Needed?

If no fitting typed matcher exists, casting is a tool to specify which overload the compiler should call:

```java
// Selects normalize(String).
when(gateway.normalize((String) any())).thenReturn("TEXT");

// Selects normalize(Long).
when(gateway.normalize((Long) any())).thenReturn("ID");
```

These casts are valid because `any()` only returns a placeholder value during matcher setup. However, they carry two drawbacks: readers must recognize that the cast only serves **overload resolution**, and `any()` can still accept `null`. Consequently, a sensible order of preference is:

1. **Concrete value:** `eq("SKU-7")` if that exact argument is required.
2. **Typed matcher:** `anyString()`, `anyLong()`, `anyList()`, `any(MyType.class)`.
3. **Typed predicate:** `argThat((List<String> values) -> ...)` when checking properties.
4. **Type witness or cast:** `ArgumentMatchers.<List<String>>any()` or `(List<String>) any()` when the options above cannot disambiguate the overload.

Never add casts blindly just to silence the compiler. The cast must target **the exact overload that production code actually calls**. If you stub the wrong overload, the real call may hit the mock's default answer, causing tests to pass falsely or fail mysteriously.

## 5. How Does `null` Affect Overloads and Matchers?

With an API overloading `normalize(String)` and `normalize(Long)`, even a bare `null` literal is **ambiguous**:

```java
// Does not compile: Java cannot choose between String and Long.
// gateway.normalize(null);

// Explicitly selects normalize(String).
gateway.normalize((String) null);
```

In stubbing/verification, distinguish these matchers:

| Matcher | Matches `null`? | Typical Meaning |
|---|---|---|
| `any()` | **Yes** | Matches any argument, including `null` |
| `anyString()` | **No** | Any non-null `String` |
| `any(Long.class)` | **No** | Any non-null `Long` |
| `anyList()` | **No** | Any non-null `List` |
| `nullable(String.class)` | **Yes** | `String` or `null` |
| `isNull()` | **Only `null`** | Case where argument has no value |
| `eq("SKU-7")` | **No** | Exact string `SKU-7` |

Example stubbing specifically for passing `null` to the `String` overload:

```java
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.when;

when(gateway.normalize((String) isNull())).thenReturn("MISSING");
```

The `(String)` cast exists only so Java picks the right overload; `isNull()` is the matcher requiring `null`. If the API must accept both strings and `null`, use `nullable(String.class)` instead of `anyString()`. In real systems, it is often cleaner for the service to **validate null inputs at the boundary** and for tests to verify the business exception there.

## 6. Primitive Parameters, Boxed Types, and Unboxing Errors

The generic `any()` matcher returns a generic reference type; when Java expects `int`, the `null` placeholder can be **unboxed** and throw a `NullPointerException` right during test setup.

```java
interface RatingGateway {
    String describe(int rating);
    String describe(Integer rating);
}

RatingGateway ratings = org.mockito.Mockito.mock(RatingGateway.class);

// Avoid: any() can return null and get unboxed to int.
// when(ratings.describe((int) any())).thenReturn("OK");

// Right: anyInt() returns an int placeholder and picks the primitive int overload.
when(ratings.describe(org.mockito.ArgumentMatchers.anyInt()))
    .thenReturn("NUMBER");
```

To target the boxed `Integer` overload, use a reference-typed matcher:

```java
when(ratings.describe(
    org.mockito.ArgumentMatchers.any(Integer.class)
)).thenReturn("BOXED");
```

`anyInt()` is not a matcher for `null`. To test the `Integer` overload receiving null:

```java
when(ratings.describe(
    (Integer) org.mockito.ArgumentMatchers.isNull()
)).thenReturn("NO-RATING");
```

**Subtle detail:** `int` and `Integer` can be two distinct overloads. `anyInt()` selects the `int` method in this example; `any(Integer.class)` selects the `Integer` method. Mockito does not "automatically convert" a stub from one overload to the other. If production code calls a different overload from the stub, it may still get the default return value.

## 7. The Rule: "If a Matcher Is Used, All Arguments Must Be Matchers"

Mockito forbids mixing matchers with plain arguments **within the same stubbing/verification invocation**, unless plain values are wrapped in `eq(...)` or an appropriate matcher.

```java
interface DispatchClient {
    void dispatch(String topic, java.util.List<String> labels);
}

DispatchClient dispatcher = org.mockito.Mockito.mock(DispatchClient.class);
dispatcher.dispatch("labels", java.util.List.of("A", "B"));

// Wrong: mixing literal "labels" with matcher anyList().
// verify(dispatcher).dispatch("labels", anyList());

// Right: both arguments are expressed with matchers.
verify(dispatcher).dispatch(
    org.mockito.ArgumentMatchers.eq("labels"),
    org.mockito.ArgumentMatchers.anyList()
);
```

The error is usually `InvalidUseOfMatchersException` or a message like "n matchers expected, m recorded." `eq("labels")` still checks **by value**; wrapping it simply lets Mockito record matchers consistently for the call. No matchers are needed when all arguments are concrete values:

```java
verify(dispatcher).dispatch("labels", java.util.List.of("A", "B"));
```

Another mistake is calling `anyString()` outside `when` or `verify`, saving its return value, and passing it to a real function. Mockito matchers are **matching configuration**, not data generators; misusing them can leak a registered matcher and break a subsequent stubbing call.

## 8. Full Example: Real SUT, Mocked Overloaded Gateway

We have a service that normalizes a single label and stores multiple labels. The SUT runs real logic; the gateway is mocked to isolate side effects:

```java
import java.util.List;

final class LabelService {
    private final LabelGateway gateway;

    LabelService(LabelGateway gateway) {
        this.gateway = gateway;
    }

    String normalizeSingle(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("label must not be blank");
        }
        return gateway.normalize(raw.trim());
    }

    void publishAll(List<String> rawLabels) {
        if (rawLabels == null || rawLabels.isEmpty()) {
            throw new IllegalArgumentException("labels required");
        }
        List<String> cleaned = rawLabels.stream()
            .map(String::trim)
            .toList();
        gateway.store(cleaned);
    }
}
```

**JUnit 5 + Mockito** (Java 17+):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class LabelServiceTest {
    @Mock LabelGateway gateway;
    @Captor ArgumentCaptor<List<String>> labelsCaptor;

    @Test
    void normalizesTextUsingStringOverload() {
        when(gateway.normalize(eq("coffee"))).thenReturn("COFFEE");
        LabelService service = new LabelService(gateway);

        assertEquals("COFFEE", service.normalizeSingle("  coffee  "));
        verify(gateway).normalize("coffee");
    }

    @Test
    void storesExactlyTheCleanedLabels() {
        LabelService service = new LabelService(gateway);

        service.publishAll(List.of(" A ", " B "));

        verify(gateway).store(labelsCaptor.capture());
        assertEquals(List.of("A", "B"), labelsCaptor.getValue());
    }

    @Test
    void rejectsBlankInputBeforeCallingGateway() {
        LabelService service = new LabelService(gateway);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.normalizeSingle("   ")
        );
        verifyNoInteractions(gateway);
    }
}
```

In `storesExactlyTheCleanedLabels`, `@Captor ArgumentCaptor<List<String>>` is initialized by `MockitoExtension`. Calling `capture()` returns type `List<String>` based on the **captor's declaration**, so Java selects `store(List<String>)` instead of `store(String)`. The captured value checks that the service trimmed whitespace and preserved list order. We do not need `verifyNoMoreInteractions(gateway)` unless the contract forbids additional interactions.

**When should `argThat` be used instead of `ArgumentCaptor`?** `argThat` works well for expressing a concise condition right inside `verify`; a captor is better when checking multiple properties or multiple invocations. If you only need to compare an immutable list, `verify(gateway).store(List.of("A", "B"))` is even shorter. Choose according to the complexity of the contract.

## 9. Overly Broad Matchers Can Make Tests Pass for the Wrong Reason

Suppose the contract requires calling `normalize(String)` with the trimmed string. The following test is not strict enough:

```java
when(gateway.normalize(
    org.mockito.ArgumentMatchers.anyString()
)).thenReturn("COFFEE");

assertEquals("COFFEE", service.normalizeSingle("  coffee  "));
```

If the implementation is changed to `gateway.normalize(raw)` **without trimming**, `anyString()` still matches and returns `COFFEE`; the assertion still PASSES. The test missed the bug of passing the wrong argument. An exact stub paired with `verify` or `ArgumentCaptor` clarifies the contract:

```java
when(gateway.normalize(eq("coffee"))).thenReturn("COFFEE");
assertEquals("COFFEE", service.normalizeSingle("  coffee  "));
verify(gateway).normalize("coffee");
```

Never assume broader matchers make tests more flexible and better. **Refactorability** comes from testing only observable requirements; **bug-catching power** comes from testing those requirements strictly enough. Pick `any...` for irrelevant data, and `eq(...)` or `argThat(...)` when values are part of the contract.

### A Manual Mutation Experiment

In `LabelService.normalizeSingle`, temporarily change:

```diff
- return gateway.normalize(raw.trim());
+ return gateway.normalize(raw);
```

The test containing `verify(gateway).normalize("coffee")` must **FAIL** because the real call receives `"  coffee  "`. If the test used `anyString()` in both stubbing and verification, that mutant could go undetected. After observing the failure, **restore the correct code** and verify the test passes again.

## 10. Common Errors Troubleshooting Table

| Symptom | Cause | Resolution |
|---|---|---|
| `reference to method is ambiguous` | `any()` cannot disambiguate the target overload | Use a typed matcher, type witness, or cast |
| Stub misses despite "same method name" | Java picked a different overload in the stub or SUT call | Check actual signatures and static argument types |
| `NullPointerException` right when stubbing a method taking `int` | `any()` returned a `null` placeholder that got unboxed | Use `anyInt()` or `eq(int_value)` |
| `anyString()` does not match a call with `null` | Typed matchers exclude `null` | Use `isNull()` or `nullable(String.class)` if allowed by contract |
| `InvalidUseOfMatchersException` | Mixing matchers and literals in one call or misplacing matchers | Wrap remaining values in `eq(...)`; use matchers only in Mockito APIs |
| `anyList()` passes lists with wrong contents | Matcher only checks for a non-null `List` | Use `eq(List.of(...))`, `argThat`, or a captor |
| Test FAILS when refactoring a helper even though output is unchanged | `verify` checks too many internal details | Keep assertions on outputs; verify business boundaries |

For **varargs** and arrays, whether Mockito matches the whole array or individual elements depends on the matcher form and Mockito version. When an overloaded API involves varargs, disambiguate the signature with an explicit array type (e.g., `any(String[].class)`) and test zero/one/many arguments; avoid assuming `any()` carries the same meaning across all signatures.

## 11. Self-Check Questions

**Question 1.** Given `normalize(String)` and `normalize(Long)`, why might `normalize(any())` fail to compile?

**Answer:** Because `any()` is generic and Java cannot infer which overload to call. Use `anyString()`, `any(Long.class)`, or an appropriate type witness/cast.

**Question 2.** Does `ArgumentMatchers.<List<String>>any()` verify that the list's actual elements are `String`s?

**Answer:** No. The type witness guides compile-time type inference; runtime generics undergo type erasure. Use `argThat`, `eq`, or a captor if contents must be checked.

**Question 3.** Can you write `verify(client).dispatch("labels", anyList())`?

**Answer:** No. Once one argument in a call uses a matcher, the remaining arguments must also be matchers; use `eq("labels")` alongside `anyList()`.

**Question 4.** Does `anyString()` match `null`? If you specifically need `null`, what should you do?

**Answer:** No. Use `isNull()`; if overloads are ambiguous, add a cast such as `(String) isNull()`.

**Question 5.** In a test, does casting `(String) any()` turn the matcher into "only non-null strings"?

**Answer:** No. The cast only helps the compiler pick the overload; `any()` remains broad and can match `null`. Choose a matcher with clear semantics.

**Question 6.** When should you use `ArgumentCaptor<List<String>>` instead of `anyList()`?

**Answer:** When you need to inspect **the exact list produced by the SUT**—for example, confirming every label was trimmed and order stayed intact—rather than merely checking that some `List` was passed.

### Key Takeaways

- **Java resolves overloads before Mockito matches values**. Matchers need the right static type so tests compile against the intended signature.
- `anyString()`, `anyList()`, and `any(Class)` clarify types and generally **do not match null**; `any()` can match null.
- **Generic type witnesses** and **casts** help select overloads; they do not verify generic element types at runtime.
- For primitive parameters, use `anyInt()`, `anyLong()`, etc., to avoid null-unboxing and hit the right overload.
- Never mix matchers with literals in the same invocation; use `eq(...)` when exact value matching is needed.
- Stub and verify only arguments belonging to the **business contract**; use `ArgumentCaptor` or `argThat` when deeper content inspection is needed, and avoid asserting excessive implementation details.
