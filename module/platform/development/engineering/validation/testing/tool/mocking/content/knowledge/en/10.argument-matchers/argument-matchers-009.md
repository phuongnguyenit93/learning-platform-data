# Matching Collections, Arrays, and Varargs Across Mockito Versions

## 1. Why Do These Three Parameter Types Easily Cause Mistakes in Tests?

In Java unit tests, Mockito uses **argument matchers** to decide which invocations are *stubbed* with `when(...).thenReturn(...)` or verified with `verify(...)`. For simple parameters such as `String` or `int`, the intent is usually straightforward. With **collections**, **arrays**, and **varargs** (`String... values`), however, the same phrase "match any" can carry three different meanings:

- **Match container type:** Any non-null `List` is accepted, without checking elements.
- **Match container contents:** The list/array must hold values conforming to the contract.
- **Match varargs call structure:** May need to distinguish **0**, **1**, **2** elements or **the entire array** of arbitrary length.

Notably, **Mockito 5.0 changed how varargs matching works** compared to older versions. If you copy a test using `any()` from Mockito 4 into Mockito 5 without reviewing expectations, the test can change meaning while still compiling cleanly.

Learning objectives:

1. Choose among `anyList()`, `anySet()`, `anyMap()`, `eq(...)`, and `argThat(...)` according to the level of checking required.
2. Match primitive or object arrays using `aryEq(...)`, and know when to use `ArgumentCaptor` to inspect contents.
3. Distinguish matching **a single varargs element** from **the entire varargs array** in Mockito 5.
4. Recognize Mockito 4/5 differences, nullability semantics, and errors such as `InvalidUseOfMatchersException`, mismatches, or overly brittle tests.

The examples below use **Java 17, JUnit Jupiter, and Mockito 5.x**; syntax is illustrated for Mockito 5 and should not be assumed to apply verbatim to Mockito 4 or earlier. Your project needs `mockito-core`, `mockito-junit-jupiter`, and JUnit Jupiter on the test classpath.

## 2. Two Questions Before Choosing a Matcher

Before every `when(...)` or `verify(...)`, ask:

1. **Which parameters belong to the business contract?** If recipients or item order matter, do not skip them with `anyList()`.
2. **Which Java type carries that data?** `List<String>` differs from `String[]`; `String...` is represented as an array by Java yet has special call syntax and matching mechanics.

| Parameter Type | Want to check type/non-null | Want to check contents |
| --- | --- | --- |
| `List<String>` | `anyList()` | `eq(List.of(...))`, `argThat(...)`, or captor |
| `Set<String>` | `anySet()` | `eq(Set.of(...))` or `argThat(...)` |
| `Map<String, Integer>` | `anyMap()` | `eq(Map.of(...))` or `argThat(...)` |
| `byte[]` | `any(byte[].class)` | `aryEq(new byte[]{...})` or captor + `assertArrayEquals` |
| `String...` in Mockito 5 | `any(String[].class)` for the whole array | Per-element matchers, or array captor |

**Note:** `anyList()` only proves the argument is a non-null list. It **does not** guarantee the list is non-empty, has valid emails, has the right order, or has the right size.

## 3. Collections: Type Matching, Value Equality, or Custom Conditions?

### 3.1. Collection Matchers and Null Rules

Mockito provides common collection matchers:

```java
anyList()
anySet()
anyMap()
anyCollection()
anyIterable()
```

In modern Mockito, these match **non-null** collections/iterables of the corresponding type; to check `null`, use `isNull()`, and to accept both `null` and a properly typed value, consider `nullable(List.class)` when compatible with the signature.

For example, given an interface:

```java
interface RecipientRepository {
    long countActive(java.util.List<String> emails);
}
```

You can stub all non-null lists:

```java
RecipientRepository repository = mock(RecipientRepository.class);
when(repository.countActive(anyList())).thenReturn(2L);
```

That **does not verify email contents**. If the business rule only cares about the SUT's aggregated output and email values do not affect the tested branch, a broad matcher may be reasonable. If passing **exact two recipients** is an important condition, it is too broad.

Legacy APIs such as `anyListOf(String.class)`, `anySetOf(...)`, and `anyMapOf(...)` were once used to support generics in older versions, but were deprecated and removed from newer APIs. With modern Java and Mockito 5, prefer `anyList()`, `anySet()`, and `anyMap()` instead of copying outdated examples.

### 3.2. `eq(...)` to Check the Entire Collection

For collections with value-based `equals` such as standard `List`, `Set`, and `Map` implementations:

```java
verify(gateway).sendRecipients(
        eq("CMP-1"),
        eq(List.of("lan@example.test", "minh@example.test"))
);
```

- `List.equals` considers **element order**; swapping `lan` and `minh` will not match.
- `Set.equals` compares membership without requiring iteration order.
- `Map.equals` compares key → value mappings regardless of iteration order.

These properties come from Java, not a secret Mockito comparison rule. Pick the collection type matching the contract: if recipient order does not matter, use a `Set` or an order-independent assertion rather than forcing a `List` to match index by index.

If a test uses `eq(...)` in a multi-parameter call, **every parameter of that call must also be supplied using a matcher** (`eq(...)`, `any...()`, `isNull()`, etc.). Wrong and right examples:

```java
// WRONG: mixing a matcher with a string literal for two parameters.
verify(gateway).sendRecipients("CMP-1", anyList());

// RIGHT: all parameters are represented by matchers.
verify(gateway).sendRecipients(eq("CMP-1"), anyList());
```

Mockito reports `InvalidUseOfMatchersException` for mixing matchers and literals like this. **The return value of a matcher is a placeholder**, not a data variable to save and reuse outside `when`/`verify`.

### 3.3. `argThat(...)` When Only a Property Matters

Suppose the requirement is that **the recipient list is non-empty and must contain the owner**, while additional recipients are allowed:

```java
verify(gateway).sendRecipients(
        eq("CMP-1"),
        argThat((List<String> recipients) ->
                recipients != null
                        && !recipients.isEmpty()
                        && recipients.contains("lan@example.test"))
);
```

Do not write `argThat(list -> list.size() == 2)` if the list can be `null` on a code path or the API permits `null`; matchers should handle null safely. Furthermore, the predicate should check data only, **without side effects** or calling assertions inside the matcher. For a complex object requiring multiple assertions with readable error messages, using `ArgumentCaptor` after the call is usually better.

## 4. Java Arrays: Checking Type vs. Checking Elements

Arrays follow different equality rules from collections. In Java, a `byte[]` or `String[]` does not implement content-based `equals` like `List`. To express **arrays with equal elements**, Mockito provides `AdditionalMatchers.aryEq(...)`.

```java
import static org.mockito.AdditionalMatchers.aryEq;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

// The checksum array must have the exact two bytes required by the contract.
verify(gateway).sendChecksum(
        eq("CMP-1"),
        aryEq(new byte[] {1, 2}));

// Only confirms it is a non-null byte array, without constraining contents.
verify(gateway).sendChecksum(
        eq("CMP-1"),
        any(byte[].class));
```

`aryEq` provides overloads for primitive and object arrays. It helps tests express **contents** instead of accidentally comparing array object identity. Meanwhile, `same(originalArray)` means something else: checking identity, which is usually too strict if the SUT is allowed to make defensive copies.

You can also use a partial predicate:

```java
verify(gateway).sendChecksum(
        eq("CMP-1"),
        argThat((byte[] bytes) ->
                bytes != null && bytes.length == 2 && bytes[0] == 1));
```

This matcher checks only the length and the first byte; it **does not** verify the second byte is right. If full data verification is required, `aryEq` or `ArgumentCaptor<byte[]>` with `assertArrayEquals` is clearer.

Do not confuse these three approaches:

| Syntax | What is guaranteed |
| --- | --- |
| `any(byte[].class)` | Non-null `byte[]` of any length/content |
| `aryEq(new byte[]{1, 2})` | Array contents must match element-by-element |
| `same(bytes)` | Must be **the exact same array object** |

## 5. Varargs Are Actually Arrays, Yet Have Two Matching Modes

At the Java level, the declaration:

```java
void sendLabels(String campaignId, String... labels);
```

has a trailing parameter of type `String[]`. Callers can invoke:

```java
gateway.sendLabels("CMP-1");                     // 0 labels
gateway.sendLabels("CMP-1", "daily");            // 1 label
gateway.sendLabels("CMP-1", "daily", "vn");      // 2 labels
gateway.sendLabels("CMP-1", new String[]{"daily", "vn"}); // passing an array
```

In Mockito, we must distinguish **element-level matchers** from **whole-array matchers**. This is a key change in **Mockito 5.0**.

### 5.1. Varargs Matcher Table in Mockito 5

Assume `gateway.sendLabels("CMP-1", ...)` occurs once per test with the appropriate matchers imported:

| Verification Intent | Mockito 5 |
| --- | --- |
| **Zero** varargs elements | `verify(gateway).sendLabels(eq("CMP-1"));` |
| **Exactly one** non-null element | `verify(gateway).sendLabels(eq("CMP-1"), any(String.class));` |
| **Exactly two** non-null elements | `verify(gateway).sendLabels(eq("CMP-1"), any(String.class), any(String.class));` |
| **Whole array**, any element count (0, 1, 2, ...), non-null | `verify(gateway).sendLabels(eq("CMP-1"), any(String[].class));` |
| **Two specific values in order** | `verify(gateway).sendLabels(eq("CMP-1"), eq("daily"), eq("vn"));` |

In Mockito 5, `any()` in a varargs position **no longer means covering any number of elements** as in the old behavior. When you want one element, `any(String.class)` makes the intent clear and ensures the element is non-null. When you want the entire array, `any(String[].class)` explicitly states array-level matching.

With `sendLabels("CMP-1", new String[]{"daily", "vn"})`, passing an array does not make Mockito treat it as "one label": the element count in the array is still **two**. If the contract requires two exact labels, match two labels rather than assuming an array call counts as one label.

### 5.2. How Do Mockito 4 and Earlier Differ?

In the older mechanism prior to Mockito 5, `any()` had "vararg-aware" behavior allowing that matcher to match **0, 1, or more** varargs elements; consequently `when(mock.call(any()))` could not reliably express **exactly one** element.

Starting with Mockito 5.0, `ArgumentMatcher.type()` tells the engine whether a matcher applies to **a single element** or **the entire array**. Array-typed matchers such as `any(String[].class)` match the whole varargs parameter, whereas `String`-typed matchers apply to individual elements.

| Topic | Mockito 4 / Earlier | Mockito 5.x |
| --- | --- | --- |
| `any()` at varargs position | Could match multiple varargs lengths | Matches a single varargs element |
| Expressing whole-array match | Relied on legacy matching details, easily misunderstood | `any(String[].class)` matches the whole array |
| Separating element vs. array matching in custom matchers | `type()` API absent | `ArgumentMatcher.type()` distinguishes them |
| Captor for single element vs. whole array | Needed version-specific verification | Clear choice between `ArgumentCaptor<String>` and `ArgumentCaptor<String[]>` |

**Upgrade principle:** Do not guess based on the name `any()`; review varargs tests covering 0/1/n elements, use typed matchers in Mockito 5, and inspect mismatch messages if test behavior shifts. Old examples using `anyVararg()` were deprecated long ago and should not be copied into Mockito 5 tests.

### 5.3. Custom Matcher for **the Whole** Varargs Array

For collections or arrays in regular parameters, `argThat(lambda)` is straightforward. Specifically for **varargs in Mockito 5**, if you want a lambda to inspect **the entire array** (rather than individual elements), implement `ArgumentMatcher<String[]>` and override `type()`:

```java
import org.mockito.ArgumentMatcher;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;

ArgumentMatcher<String[]> atLeastTwoLabels = new ArgumentMatcher<>() {
    @Override
    public boolean matches(String[] values) {
        return values != null && values.length >= 2;
    }

    @Override
    public Class<?> type() {
        return String[].class; // Matcher accepts the whole varargs array.
    }
};

verify(gateway).sendLabels(
        eq("CMP-1"),
        argThat(atLeastTwoLabels));
```

If you omit `type()`, Mockito can treat the matcher at the element level and prevent the test from meaning "at least two labels." This override is a **Mockito 5+** API; on Mockito 4, code with `@Override type()` will not work the same way.

Skip custom matchers if a simpler check suffices: verifying two specific labels with `eq("daily"), eq("vn")` or capturing the array to assert its contents is much easier to read.

## 6. Complete Example: An SUT Sending a Collection, an Array, and Varargs

Consider a campaign publishing service. Business requirements:

- Send the **exact list of recipients** in order.
- Send the checksum as a `byte[]` with **exact contents**.
- Send campaign labels as varargs **in exact order**, allowing 0 or more labels.
- Reject blank IDs, empty recipient lists, or empty checksums before calling the outbound port.

This is a good fit for `verify(...)`: the SUT's observable output consists of **messages dispatched to an infrastructure boundary**, with no return value to check via `assertEquals`.

### 6.1. Collaborator Contract

```java
// CampaignGateway.java
package com.example.campaign;

import java.util.List;

public interface CampaignGateway {
    void sendRecipients(String campaignId, List<String> recipients);
    void sendChecksum(String campaignId, byte[] checksum);
    void sendLabels(String campaignId, String... labels);
}
```

### 6.2. System Under Test

```java
// CampaignPublisher.java
package com.example.campaign;

import java.util.List;
import java.util.Objects;

public final class CampaignPublisher {
    private final CampaignGateway gateway;

    public CampaignPublisher(CampaignGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    public void publish(String campaignId,
                        List<String> recipients,
                        byte[] checksum,
                        String... labels) {
        if (campaignId == null || campaignId.isBlank()) {
            throw new IllegalArgumentException("campaignId is required");
        }
        if (recipients == null || recipients.isEmpty()) {
            throw new IllegalArgumentException("recipients are required");
        }
        if (checksum == null || checksum.length == 0) {
            throw new IllegalArgumentException("checksum is required");
        }
        Objects.requireNonNull(labels, "labels");

        // Copy so outgoing data does not share containers held by the caller.
        gateway.sendRecipients(campaignId, List.copyOf(recipients));
        gateway.sendChecksum(campaignId, checksum.clone());
        gateway.sendLabels(campaignId, labels.clone());
    }
}
```

The example uses `List.copyOf` (Java 10+) and `clone()` to create copies; therefore **verifying object identity** via `same(...)` is inappropriate. We only need to observe the outgoing contents. `List.copyOf` also rejects null elements; in a real system, inputs should be validated per the exact contract.

### 6.3. Main Test: `eq(List)`, `aryEq`, and Per-Element Varargs Matchers

Place the test in `src/test/java/com/example/campaign/CampaignPublisherTest.java`:

```java
package com.example.campaign;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.AdditionalMatchers.aryEq;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class CampaignPublisherTest {
    @Mock CampaignGateway gateway;

    @Test
    void sendsCorrectRecipientsChecksumAndLabels() {
        CampaignPublisher publisher = new CampaignPublisher(gateway);

        publisher.publish(
                "CMP-1",
                List.of("lan@example.test", "minh@example.test"),
                new byte[] {1, 2},
                "daily", "vn");

        // List: value equality and exact recipient order.
        verify(gateway).sendRecipients(
                eq("CMP-1"),
                eq(List.of("lan@example.test", "minh@example.test")));

        // Byte array: compare contents, not reference.
        verify(gateway).sendChecksum(
                eq("CMP-1"),
                aryEq(new byte[] {1, 2}));

        // Mockito 5: match two specific varargs elements.
        verify(gateway).sendLabels(
                eq("CMP-1"),
                eq("daily"), eq("vn"));
    }

    @Test
    void rejectsEmptyRecipientsWithoutTouchingGateway() {
        CampaignPublisher publisher = new CampaignPublisher(gateway);

        assertThrows(IllegalArgumentException.class,
                () -> publisher.publish(
                        "CMP-1", List.of(), new byte[] {1}));

        verifyNoInteractions(gateway);
    }
}
```

The first test proves the SUT forwards the right three datasets across the collaborator. The second test proves invalid data is blocked **before sending**: this is a clear anti-side-effect requirement, making `verifyNoInteractions` meaningful. Avoid mechanically adding `verifyNoMoreInteractions(gateway)` if the contract permits the SUT to add other calls during refactoring.

## 7. Capturing Arguments with `ArgumentCaptor` for Clear Assertions

With arrays and varargs, a captor is especially helpful when you want to inspect actual data rather than cramming every condition into `argThat(...)`.

In the same test class with `MockitoExtension`, you can declare:

```java
@Captor ArgumentCaptor<byte[]> checksumCaptor;
@Captor ArgumentCaptor<String[]> labelsCaptor;
```

After running `publisher.publish(...)`:

```java
verify(gateway).sendChecksum(
        eq("CMP-1"), checksumCaptor.capture());
assertArrayEquals(new byte[] {1, 2}, checksumCaptor.getValue());

// Mockito 5: String[] captor receives the entire varargs array.
verify(gateway).sendLabels(
        eq("CMP-1"), labelsCaptor.capture());
assertArrayEquals(new String[] {"daily", "vn"}, labelsCaptor.getValue());
```

Remember to add `import org.mockito.ArgumentCaptor;`, `import org.mockito.Captor;`, and `import static org.junit.jupiter.api.Assertions.assertArrayEquals;` at the top of the file. This is an **extension snippet** to the main test, not a standalone Java file. In Mockito 5, `ArgumentCaptor<String[]>` is designed to capture the entire varargs array; `ArgumentCaptor<String>` serves to capture individual elements. Do not assume these captor mechanics work identically across all older Mockito versions.

For collections:

```java
@Captor ArgumentCaptor<List<String>> recipientsCaptor;

verify(gateway).sendRecipients(
        eq("CMP-1"), recipientsCaptor.capture());
assertEquals(
        List.of("lan@example.test", "minh@example.test"),
        recipientsCaptor.getValue());
```

This snippet requires importing `assertEquals` if merged into the test file. Captors generally give easier-to-diagnose assertion failures than a long `argThat(...)` expression. Yet when you only need to check two fixed elements, `eq(List.of(...))` or `aryEq(...)` remains concise and sufficient.

## 8. How to Test 0, 1, and Many Varargs Elements

These three tests accurately illustrate Mockito 5's distinctions. Each test **receives a fresh mock managed per test by `MockitoExtension`**, so invocation counts never leak across scenarios. You can add them to `CampaignPublisherTest`:

```java
@Test
void zeroLabelsCanBeMatchedExactly() {
    CampaignPublisher publisher = new CampaignPublisher(gateway);
    publisher.publish("CMP-1", List.of("lan@example.test"),
            new byte[] {1});

    verify(gateway).sendLabels(eq("CMP-1"));
}

@Test
void oneLabelCanBeMatchedExactly() {
    CampaignPublisher publisher = new CampaignPublisher(gateway);
    publisher.publish("CMP-1", List.of("lan@example.test"),
            new byte[] {1}, "daily");

    verify(gateway).sendLabels(
            eq("CMP-1"), any(String.class));
}

@Test
void wholeVarargArrayCanMatchAnyLength() {
    CampaignPublisher publisher = new CampaignPublisher(gateway);
    publisher.publish("CMP-1", List.of("lan@example.test"),
            new byte[] {1}, "daily", "vn");

    verify(gateway).sendLabels(
            eq("CMP-1"), any(String[].class));
}
```

Remember to add `import static org.mockito.ArgumentMatchers.any;` if integrating into the main class. These snippets **illustrate matcher mechanics**, not a recommendation to replace the main test with `any(String[].class)`: a broad matcher only confirms a non-null array was passed without verifying the labels are right.

If a varargs call receives a **null array** passed explicitly as `(String[]) null`, `any(String[].class)` will **not** match because typed `any(Class)` excludes null. Use `isNull()` or `nullable(String[].class)` when that is genuinely a valid business case. In the `CampaignPublisher` example, a null labels array is rejected, so matching that case is unnecessary.

## 9. Common Pitfalls and How to Fix Them

| Issue | Why it causes errors or weak tests | Fix |
| --- | --- | --- |
| `anyList()` used to verify exact and complete emails | Matcher only checks for a non-null collection type | `eq(List.of(...))` or `ArgumentCaptor` |
| `any(byte[].class)` for an important checksum | Any array content is accepted | `aryEq(...)` or `assertArrayEquals` |
| Using `same(new byte[]{...})` | Two independently created arrays are different objects | Compare contents rather than identity |
| Using `any()` expecting "any number of varargs" in Mockito 5 | `any()` is no longer a whole-varargs matcher like in legacy versions | `any(String[].class)` |
| Using `any(String.class)` to match the entire array | It represents a single `String` element | Use `any(String[].class)` for the whole array |
| Writing custom `argThat` on a varargs array without `type()` | Matcher may be interpreted at element level | In Mockito 5, override `type()` to return the array class |
| `verify(mock).send("id", anyList())` | Mixing literal and matcher arguments | `verify(mock).send(eq("id"), anyList())` |
| Using a typed matcher while expecting it to match null | `anyList()` / `any(SomeClass.class)` exclude `null` | Use `isNull()` / `nullable(...)` per contract |
| Verifying every small interaction instead of business outcomes | Tests become fragile to implementation changes | Verify only boundaries/side effects that genuinely need checking |
| Upgrading Mockito 4 → 5 without reviewing varargs tests | Length-matching mechanics differ | Use typed matchers, add 0/1/n tests, read release notes |

### Note on Strict Stubbing

If you write `when(...).thenReturn(...)` with a `List` or varargs and the SUT invokes it with a different structure, `MockitoExtension` in strict mode may report an unused stubbing or argument mismatch. Do not "quick-fix" it with `anyList()` or `any(String[].class)` if the concrete data is an important part of the contract. Check **actual input**, **order**, **element count**, and **Mockito version** first.

## 10. Practice Exercises

1. **Collections:** Add a method sending recipients with `["a@example.test", "b@example.test"]`. Write two verifications: one using `anyList()` and one using `eq(List.of(...))`. Swap the two emails in the SUT and observe which matcher catches the bug.
2. **Arrays:** Have `sendChecksum` receive `new byte[]{1, 9}` while expecting `new byte[]{1, 2}`. Compare the effects of `any(byte[].class)` vs. `aryEq(...)`; choose the assertion matching the contract.
3. **Varargs:** With Mockito 5, write three tests calling `sendLabels` with 0, 1, and 2 elements. Pick matchers so each test passes only for the exact expected count.
4. **Captor:** Use `ArgumentCaptor<String[]>` to verify `["daily", "vn"]` are sent in the right order. Then change the order in the SUT and observe `assertArrayEquals` fail.
5. **Versions:** Inspect an older test using `when(mock.call(any()))` for `String... args`. Determine whether the test meant to match one element or all lengths; rewrite it with typed matchers for Mockito 5 and explain the difference.
6. **Custom matcher:** Write an `ArgumentMatcher<String[]>` accepting only arrays with at least three labels, override `type()` to return `String[].class`, and plug it into a verification with `argThat(...)`.

### Pre-Completion Checklist

- [ ] Clearly identified whether the parameter is a `List`, `Set`, `Map`, regular array, or varargs.
- [ ] Distinguished **type-only matching** from **content matching**.
- [ ] For collections, considered ordering and nullability.
- [ ] For arrays, verified contents via `aryEq` or a captor when needed.
- [ ] For Mockito 5, distinguished **element** matchers from **varargs array** matchers.
- [ ] When using any matcher, represented all arguments of that invocation with matchers.
- [ ] Avoided broad matchers just to bypass strict stubbing errors or hide wrong arguments.
- [ ] Every retained `verify(...)` protects an important business requirement.

**Key takeaway:** Collections match primarily by type or `equals` rules; arrays usually require explicit content checking; varargs require awareness of **element count** and **matching level**. The pivotal shift from Mockito 4 to Mockito 5 is that `any()` no longer represents "any varargs length": use `any(String[].class)` to match the whole array and per-element matchers when exact length matters. Keep tests focused on required behavior so they both catch bugs and stay resilient during refactoring.

### References

- [Mockito 5 — `ArgumentMatchers` Javadoc](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/ArgumentMatchers.html): `any(Class)`, `anyList()`, null rules, and varargs changes since 5.0.
- [Mockito 5 — `ArgumentMatcher.type()` Javadoc](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/ArgumentMatcher.html): distinguishing elements from raw vararg arrays.
- [Mockito — Release 5 discussion](https://github.com/mockito/mockito/issues/2802): 0/1/n varargs examples and behavior changes vs. older releases.
- [Mockito 5 — `AdditionalMatchers.aryEq` Javadoc](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/AdditionalMatchers.html): content-based array matching.
