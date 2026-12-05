# @Deprecated and Signaling API Lifecycle

## 1. Why does an API still exist while no longer recommended for use?

Software is maintained for many years: a method may be renamed for clarity, a data structure may be replaced with a safer contract, or an old implementation may no longer meet requirements. If an API is deleted immediately, code in dependent applications may fail to compile or fail to run after an upgrade. If the API is kept without notice, developers continue writing new code against a contract that is about to change.

**`@Deprecated`** solves part of that problem by attaching **lifecycle metadata** to an API element. When an element is marked deprecated, the API author communicates that **users are encouraged to switch to another option**; the compiler and development tools can display warnings. The element can still be called while it remains present in the current library version.

The `@Deprecated` mechanism has existed since Java 5 and remains very practical in modern Java. Since Java 9, the two attributes `since` and `forRemoval` more clearly communicate **when deprecation began** and **the intent to remove in the future**. This lesson focuses on current API management workflows, without relying on calling obsolete APIs as examples.

After this lesson, you can:

- Explain the exact effect and limits of `@Deprecated`.
- Use `since`, `forRemoval`, and the Javadoc `@deprecated` tag to publish API lifecycles.
- Distinguish `deprecation` warnings from `removal` warnings.
- Design a migration plan so API consumers upgrade step by step.
- Recognize impacts on source compatibility, binary compatibility, and controlled warning handling.

## 2. What does `@Deprecated` actually do?

The standard `java.lang.Deprecated` annotation informs the compiler and tools that a program element **should not be used in new code**, because a better alternative exists, there is risk, or it is no longer recommended.

Short example:

```java
class DeliveryPricing {
    @Deprecated
    static long fee(long subtotalVnd) {
        return calculateShippingFee(subtotalVnd);
    }

    static long calculateShippingFee(long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Subtotal must be non-negative");
        }
        return subtotalVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

Attaching `@Deprecated` to `fee` does not automatically do the following:

- Does not delete the method from the class.
- Does not stop the JVM from calling the existing method.
- Does not automatically redirect calls to `calculateShippingFee`.
- Does not guarantee that the behavior of the old API and the new API are equivalent.
- Does not set a removal date or break binary compatibility immediately.

The primary effect is **signaling consumers and tools**. Calls to `fee` from code compiled outside the declaration site may generate warnings. Meanwhile, fee calculation is still carried out by the method body.

`@Deprecated` can be applied to API declarations such as classes, interfaces, enums, methods, constructors, and fields; modern Java also has a mechanism for deprecating modules. This signal carries special significance for public elements because it directly impacts library consumers.

> An "old" API is not necessarily marked deprecated. Deprecation status must be determined from the contract and documentation of the actual API version in use, rather than guessed from a method's age.

## 3. Two lifecycle levels: ordinary deprecation and scheduled for removal

Since Java 9, the `Deprecated` annotation type has two optional elements:

```java
@Deprecated(since = "2.2", forRemoval = false)
```

| Attribute | Type, default | Meaning |
| --- | --- | --- |
| `since` | `String`, defaults to empty string `""` | Version **where it first became deprecated** |
| `forRemoval` | `boolean`, defaults to `false` | `true` if the author **intends to remove** the element in a future version |

### 3.1. `forRemoval = false`

```java
@Deprecated(since = "2.2", forRemoval = false)
public static long fee(long subtotalVnd) {
    return calculateShippingFee(subtotalVnd);
}
```

This is **ordinary deprecation**: discouraged in new code, yet at the time of marking there is **no specific intent to remove** the API. Consumers should still plan to migrate when an appropriate alternative exists. The default value of `forRemoval` is `false`.

### 3.2. `forRemoval = true`

```java
@Deprecated(since = "4.0", forRemoval = true)
public static long oldFee(long subtotalVnd) {
    return calculateShippingFee(subtotalVnd);
}
```

This is **terminal deprecation**: the author intends to remove the API in a future version. Call sites should be prioritized for migration because if the API is actually deleted later, consumers risk errors when compiling or running the new version.

**`forRemoval = true` does not specify a removal date.** This flag only signals **intent**; it does not promise a timeline, number of supported versions, or upgrade policy. Those details must come from release notes and the library's versioning policy.

### 3.3. Meaning of `since`

`since = "2.2"` describes **the version in which the API was first marked deprecated**, not the first version where the API was introduced. For self-developed libraries, `"2.2"` is usually the **library's** version; for JDK APIs, it is usually the JDK version.

Do not confuse two pieces of information:

| Notation | Question answered |
| --- | --- |
| `@Deprecated(since = "2.2")` | "Since when was the API recommended against?" |
| Javadoc tag `@since 1.0` | "In which version did the API first appear?" |
| `@Deprecated(forRemoval = true)` | "Does the author intend to remove the API in the future?" |

`since` is informational metadata; Java does not automatically use this string to reject calls in a particular version.

## 4. Combining `@Deprecated` with the Javadoc `@deprecated` tag

Java has **two distinct mechanisms** that should be used together when announcing a deprecated API:

1. **`@Deprecated`** written before the Java declaration: structured signal for the compiler and tools.
2. **`@deprecated`** written **inside the Javadoc comment**: explains the reason and how to migrate so developers can act on it.

Pay special attention to casing: `@Deprecated` is an annotation; `@deprecated` is a documentation tag.

```java
/**
 * Tính phí vận chuyển bằng tên phương thức cũ.
 *
 * @param subtotalVnd giá trị đơn hàng tính bằng đồng, không âm
 * @return phí vận chuyển tính bằng đồng
 * @deprecated Từ phiên bản 2.2, sử dụng
 *             {@link #calculateShippingFee(long)}.
 *             Phương thức thay thế dùng cùng đơn vị và quy tắc tính phí.
 */
@Deprecated(since = "2.2", forRemoval = false)
public static long fee(long subtotalVnd) {
    return calculateShippingFee(subtotalVnd);
}
```

A helpful notice should tell readers:

- **Why** the API is no longer recommended (e.g., unclear name or unsuitable contract).
- **Since which version** the change applies.
- **Which API replaces it**, ideally with `{@link ...}` so documentation tools generate a link.
- **Behavioral differences** when migrating: return type, units, `null` handling, exceptions, precision, side effects, and performance if relevant.
- **Urgency level**: ordinary deprecation or for removal, plus migration milestones if the project has announced them.

Per Java API guidelines, if a `@deprecated` tag is present there should be a corresponding `@Deprecated` annotation and vice versa. Adding only the annotation makes the compiler warn without telling callers how to fix it. Writing only Javadoc can make warning mechanisms inconsistent.

## 5. Complete example: old and new APIs operating together

Suppose version 2.2 of a library renames `fee` to `calculateShippingFee` to clarify units and purpose. During the transition period, the old method can **delegate** to the new method to avoid duplicating logic.

Create file `DeprecationDemo.java`:

```java
import java.lang.reflect.Method;

public class DeprecationDemo {
    public static void main(String[] args) throws NoSuchMethodException {
        long charge = ShippingFees.calculateShippingFee(100_000L);
        System.out.println(charge); // 30000

        // Nếu bỏ chú thích: lời gọi hàm cũ có thể phát cảnh báo deprecation.
        // long oldCharge = ShippingFees.fee(100_000L);

        Method oldMethod = ShippingFees.class
                .getDeclaredMethod("fee", long.class);
        Deprecated lifecycle = oldMethod.getAnnotation(Deprecated.class);

        System.out.println(lifecycle != null);        // true
        System.out.println(lifecycle.since());         // 2.2
        System.out.println(lifecycle.forRemoval());    // false
    }
}

final class ShippingFees {
    private ShippingFees() {
    }

    /**
     * Tên cũ của API tính phí.
     *
     * @deprecated Từ phiên bản 2.2, thay bằng
     *             {@link #calculateShippingFee(long)}.
     *             Hai phương thức có cùng quy tắc và đơn vị đồng.
     */
    @Deprecated(since = "2.2", forRemoval = false)
    public static long fee(long subtotalVnd) {
        return calculateShippingFee(subtotalVnd);
    }

    /** Tính phí vận chuyển theo tổng tiền đơn hàng, đơn vị VND. */
    public static long calculateShippingFee(long subtotalVnd) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException(
                    "subtotalVnd must be non-negative");
        }
        return subtotalVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

The example has two points to understand:

**First**, both methods still exist. Old callers can run on this version while new code calls `calculateShippingFee`. Marking deprecation does not rewrite call-site bytecode to the new call.

**Second**, `@Deprecated` has `RUNTIME` retention. It can be read via reflection like `getAnnotation(Deprecated.class)` for API reports or metadata checks. However, reading the annotation **is not a prerequisite** for the compiler to emit warnings; those are two independent ways of consuming the metadata.

In real code, check whether the two methods can truly be equivalent. If the new API takes extra parameters, returns a different type, or handles errors differently, you **cannot** simply delegate without accounting for the old contract. Document the migration path clearly in Javadoc.

## 6. Compiler warnings: `deprecation` and `removal`

The Java compiler distinguishes two warning categories corresponding to status:

| Category | Common condition | Meaning for callers |
| --- | --- | --- |
| `deprecation` | Using an API with `forRemoval = false` | Should find an alternative and plan migration |
| `removal` | Using an API with `forRemoval = true` | Must prioritize migration because the API is slated for removal |

Warnings may appear when using a deprecated element via invocation, access, or overriding in compiled code. The Java Language Specification defines certain exceptions to avoid redundant or unhelpful warnings (such as within the same outermost class, certain import declarations, and scopes where suppression is allowed). Therefore, **not seeing a warning at a particular spot does not prove an API is not deprecated**.

With `javac`, when wanting to check thoroughly:

```text
javac -Xlint:deprecation DeprecationDemo.java
javac -Xlint:removal DeprecationDemo.java
```

The commands above only illustrate compiler options; the example program has no direct deprecated call because that line is commented out. When uncommenting the call to `fee` in `DeprecationDemo`, you can observe the corresponding warning category.

If a project treats warnings as errors in CI, adding `@Deprecated` can require updating the build pipeline even though the old element **still works**. Library teams should announce such changes in release notes and provide a migration path.

### 6.1. Narrowly suppressing warnings when truly necessary

During a transition, you may temporarily need an adapter calling an old API. When there is a clear reason, you can temporarily suppress in a small scope:

```java
final class TemporaryShippingAdapter {
    private TemporaryShippingAdapter() {
    }

    // Chỉ giữ tại ranh giới tương thích với khách hàng cũ.
    @SuppressWarnings("deprecation")
    static long feeForOlderClient(long subtotalVnd) {
        return ShippingFees.fee(subtotalVnd);
    }
}
```

`@SuppressWarnings("deprecation")` applies to ordinary deprecation warnings, while `@SuppressWarnings("removal")` is for terminal deprecation. These are **two distinct warning categories**; do not assume the string `"deprecation"` automatically covers `"removal"`.

Suppression does not make the old method safer and does not prevent compatibility failures if the API is removed later. Tie suppression to a migration plan, a clear owner, and the smallest controllable scope.

### 6.2. A deprecated API used from another deprecated API

Under Java's warning rules, using an ordinarily deprecated API inside a declaration that is itself deprecated may suppress ordinary deprecation warnings. However, if the referenced element has `forRemoval = true`, a removal warning can still appear even when the calling code also bears `@Deprecated`. This mechanism highlights the risk that the API is expected to cease existing.

## 7. How should API lifecycle be communicated to users?

In libraries and platforms with many dependent applications, the annotation is the **starting point** of a lifecycle message, not the entire communication process. A roadmap might include these stages:

```mermaid
flowchart LR
    A[API đang hỗ trợ] --> B[Công bố API thay thế]
    B --> C[Deprecated thông thường]
    C --> D{Có kế hoạch loại bỏ?}
    D -- Chưa --> E[Duy trì và hướng dẫn di chuyển]
    D -- Có --> F[forRemoval = true]
    F --> G[Thông báo phiên bản và thời hạn]
    G --> H[Loại bỏ theo chính sách phát hành]
```

The diagram is a **recommended workflow**, not an automatic state transition performed by Java. A library may keep an ordinarily deprecated API for a long time; a terminally deprecated API is removed only when maintainers actually change the library.

For public APIs, notices should appear across appropriate channels:

| Channel | Content to communicate |
| --- | --- |
| `@Deprecated(since, forRemoval)` | Machine-readable status and compiler warnings |
| Javadoc `@deprecated` | Reason, link to replacement API, behavioral differences |
| Changelog/release notes | Version deprecation started, migration priority |
| Migration guide | Before/after code, type, exception, config, or unit changes |
| Versioning policy | Removal criteria, support window, and compatibility guarantees |
| Usage tracking | Identify remaining dependents, with appropriate measurement and data protection |

A good notice should state **concrete actions** for API users rather than a vague "no longer recommended".

## 8. Practical migration workflow for an API

Suppose a system uses `ShippingFees.fee(orderTotal)`. To migrate to `calculateShippingFee(orderTotal)` while minimizing risk:

1. **Identify the old contract.** Record currency units, input preconditions, return values, edge cases, and exceptions.
2. **Introduce the replacement API.** Write docs, add examples, and test the new behavior. For compatibility, keep the old method delegating to the new one when equivalent.
3. **Mark `@Deprecated`.** Fill in `since` and `forRemoval` per policy, and write guiding Javadoc `@deprecated`.
4. **Find call sites.** Use the IDE, source search, compiler warnings, or dependency reports to compile a list.
5. **Migrate each call site.** Compare before/after business results, especially for errors, nulls, units, and data bounds.
6. **Track completion.** Remove temporary suppressions once call sites have migrated.
7. **Consider removal only after announcing policy.** Once deletion is planned, `forRemoval=true` can be set in an appropriate release, preparing breaking changes for a later release.

Before and after at a call site:

```java
// Trước: tên API cũ, cần chuyển đổi.
// long shippingFee = ShippingFees.fee(100_000L);

// Sau: tên API mô tả rõ cách tính.
long shippingFee = ShippingFees.calculateShippingFee(100_000L);
```

In this example only the name changed because both methods behave identically. If the new API uses a `Money` object instead of `long`, migration also requires verifying unit conversion, rounding, and arithmetic correctness.

## 9. Source compatibility and binary compatibility

**Marking deprecated** and **removing an API** are two very different changes.

| Change | Common impact |
| --- | --- |
| Adding `@Deprecated` to an existing method | Callers can still compile; new warnings may appear |
| Changing `forRemoval=false` to `true` | Warnings become more urgent; API still exists until deleted |
| Modifying signature or deleting method | Old source code may fail to compile; compiled bytecode may hit linkage/runtime errors |
| Keeping a compatibility wrapper calling the new API | Supports gradual migration, provided contract and behavior fit |

For example, a compiled program references `fee(long)`. If a later library version **deletes the method** without updating/recompiling the program, the JVM may throw `NoSuchMethodError` when attempting to link that call. That is a **binary compatibility** risk, not an error caused directly by the annotation.

Similarly, if the replacement API changes parameter meanings or throws different exceptions, changing call sites might **compile cleanly yet produce different business results**. Hence contract testing and migration guides are needed, not just silencing IDE warnings.

## 10. Using reflection to read deprecation status

`@Deprecated` has `RUNTIME` retention, so a tool can read metadata on a specific element:

```java
import java.lang.reflect.Method;

Method method = ShippingFees.class.getDeclaredMethod("fee", long.class);
Deprecated annotation = method.getAnnotation(Deprecated.class);

if (annotation != null) {
    System.out.println("Deprecated since: " + annotation.since());
    System.out.println("For removal: " + annotation.forRemoval());
}
```

This suits API reporting tools or checking metadata presence on declared elements. However, detecting it does not mean you can infer the **actual removal date**. Only the library author's announcements confirm policy.

When checking a method's metadata, look up the **exact signature and declaring type**. An annotation on a superclass method does not mean that metadata automatically appears directly on an overriding method in a subclass.

In real systems, reflection scanning is unnecessary when you simply want to avoid deprecated APIs: the compiler, IDE, and API docs usually provide more useful signals.

## 11. Common pitfalls

| Pitfall | Consequence | Correct practice |
| --- | --- | --- |
| Thinking `@Deprecated` stops a method from running | Misunderstands runtime risk and behavior | Verify whether the API still exists in the version in use |
| Adding only the annotation without guiding Javadoc | Users see warnings without knowing what to switch to | Write `@deprecated`, reason, and link to replacement |
| Using `since` as the API's introduction version | Incorrect metadata semantics | `since` in the annotation is when **deprecation started** |
| Assuming `forRemoval=true` means deletion in the very next release | Misjudges upgrade schedules | Read actual release plans and policies |
| Hiding all warnings with `@SuppressWarnings` on an entire package/class | Loses signal when new dependencies appear | Limit suppression to needed adapters or transition blocks |
| Migrating an API solely by renaming | Misses changes in types, units, and behavior | Compare contracts and test before/after |
| Deleting old API immediately in a minor patch | Risk of breaking source and compiled code | Follow compatibility policies and announce changes |
| Treating ordinary and removal warnings as identical | Wrong prioritization | Distinguish `"deprecation"` and `"removal"` |

When encountering deprecation warnings in a project, prioritize **reading the API documentation** and identifying the migration path. If no replacement exists yet, track the dependency and clarify policy with the library owner.

## 12. Self-check exercises

### Exercise 1: Predict meaning

```java
@Deprecated(since = "3.1", forRemoval = false)
public static String formatLegacy(String text) {
    return text.trim();
}
```

**Question:** Can we state the function will be deleted in version 3.2? What does `since` mean?

**Answer:** No. `since = "3.1"` indicates the version when deprecation started. `forRemoval=false` says that at the time of marking there is no specific intent to delete the function; it provides no removal schedule.

### Exercise 2: Two warning types

```java
@Deprecated(since = "4.0", forRemoval = true)
public static int oldLimit() {
    return 10;
}
```

**Question:** Which warning type must be considered when other code calls `oldLimit()`? Which suppression matches the category?

**Answer:** This is **terminal deprecation**, associated with the `removal` category. If a temporary call must remain, the matching suppression is `@SuppressWarnings("removal")` in a small scope with justification; the preferred path remains migrating to the replacement API.

### Exercise 3: Complete the notice

Suppose old method `long shipping(long vnd)` is replaced by `long calculateShippingFee(long vnd)` from version 2.5. Both methods share the same unit and calculation rules. Write the appropriate annotation and Javadoc.

**Reference answer:**

```java
/**
 * Tính phí vận chuyển qua tên gọi cũ.
 *
 * @deprecated Từ phiên bản 2.5, dùng
 *             {@link #calculateShippingFee(long)}.
 *             Đơn vị và hành vi được giữ nguyên.
 */
@Deprecated(since = "2.5", forRemoval = false)
public static long shipping(long vnd) {
    return calculateShippingFee(vnd);
}
```

The snippet above is a method placed in the same class declaring `calculateShippingFee(long)`. If policy has announced removing `shipping`, update `forRemoval` and the corresponding instructions.

### Exercise 4: Assess compatibility

A team deletes an old method after marking it `@Deprecated`. Another application still runs bytecode compiled against a prior version that uses this method.

**Answer:** There is a risk of `NoSuchMethodError` or other compatibility errors when running with the new library version, depending on how old code links to the API. Having marked `@Deprecated` does not automatically upgrade application code. Release policies and an actionable migration path are required.

### Exercise 5: Choose handling approach

During an upgrade, a single adapter still calls an ordinarily deprecated API; the rest of the system has migrated to the new API. Should `@SuppressWarnings("deprecation")` be placed on the entire module?

**Answer:** No. If the adapter must exist, apply suppression at the appropriate method/declaration scope, document the reason, and track removal of the adapter. That way, new warnings elsewhere still appear.

## 13. Reference documentation

- [Java SE 25 API — Deprecated](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Deprecated.html): meaning of `since`, `forRemoval`, retention, and combining with Javadoc.
- [Java Language Specification — `9.6.4.6 @Deprecated](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.6): ordinary/terminal deprecation and warning emission rules.
- [Java Language Specification — `9.6.4.5 @SuppressWarnings](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.5): distinguishing `deprecation` and `removal` warning categories.
- [Oracle — How to Deprecate APIs](https://docs.oracle.com/en/java/javase/25/core/how-deprecate-apis.html): combining the annotation with Javadoc tags and API notification policies.
- [Java SE 25 API — SuppressWarnings](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/SuppressWarnings.html): scope and meaning of warning suppression.

**Remember:** `@Deprecated` marks an API element that users should stop depending on; `since` states when deprecation started and `forRemoval` expresses intent to remove. For API lifecycle signaling to be valuable, combine metadata, Javadoc, a replacement API, release policies, and compatibility testing during migration.
