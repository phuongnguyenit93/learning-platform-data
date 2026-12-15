# Keeping Examples Synchronized When Renaming Methods, Signatures, or Exception Behavior

## 1. Documentation Examples Are Part of the API Contract

When a Java library renames a method, adds parameters, changes a return type, or changes which exceptions may be thrown, every related example and explanation must be reviewed. A Javadoc page can still build cleanly even when sample code calls an old method, describes parameters inaccurately, or promises an exception the implementation no longer throws.

To prevent this, treat the following items as a unit that changes together:

1. **API declaration:** method name, parameters, return type, `throws` clause, and actual behavior.
2. **Documentation comments:** description, `@param`, `@return`, `@throws`, `@deprecated`, `@since`, and `{@link}` references.
3. **Examples:** inline snippets, external snippets, READMEs, or examples inside tests.
4. **Tests:** tests confirming normal behavior, boundary inputs, and exception types.
5. **Migration guide:** how long the old API remains supported, the replacement API, and semantic differences.

DocLint catches many references and tags out of sync with declarations. The compiler catches examples calling removed methods or passing mismatched argument types. Tests catch runtime behavior and exceptions differing from documentation. Each tool checks one piece; combine all of them to keep documentation accurate after API changes.

This lesson belongs to the **Documentation Verification** section of the **JAVA_VERSION_JAVA18** module. The examples use modern Java syntax and Javadoc features still supported in current JDKs. The focus is on API evolution, preserving compatibility, and keeping code samples aligned when methods or exception contracts change.

### Learning Objectives

After this lesson, you will be able to:

- Identify the impact of renaming methods, changing parameter types, and changing return types.
- Distinguish source compatibility, binary compatibility, and behavioral compatibility.
- Preserve legacy methods using deprecated adapters when a migration path is needed.
- Update `@param`, `@return`, `@throws`, `@deprecated`, and `{@link}` for the new API.
- Write tests for checked and unchecked exceptions, including changed throw conditions.
- Compile external snippets with the API and validate Javadoc in CI.
- Use API compatibility checkers to detect changes that could break clients.

## 2. An Example API Before Changes

Suppose a billing library provides `ReceiptService`. In version 1, callers create receipts via `create(customerId, amount)`. The API defaults to USD.

`Receipt.java`:

```java
package com.example.billing;

import java.math.BigDecimal;
import java.util.Currency;

public record Receipt(
        String customerId,
        BigDecimal amount,
        Currency currency
) {
}
```

`ReceiptService.java` version 1:

```java
package com.example.billing;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public final class ReceiptService {
    private static final Currency USD = Currency.getInstance("USD");

    private ReceiptService() {
    }

    /**
     * Creates a receipt in USD for a customer.
     *
     * @param customerId customer ID, must not be null or blank
     * @param amount amount must be greater than 0
     * @return the created receipt
     * @throws NullPointerException if customerId or amount is null
     * @throws IllegalArgumentException if customerId is blank or amount is non-positive
     */
    public static Receipt create(String customerId, BigDecimal amount) {
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(amount, "amount");
        if (customerId.isBlank()) {
            throw new IllegalArgumentException("customerId must not be blank");
        }
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        return new Receipt(customerId, amount, USD);
    }
}
```

The external snippet sits beside the package source in `snippet-files`:

```text
src/main/java/com/example/billing/
├── Receipt.java
├── ReceiptService.java
└── snippet-files/
    └── ReceiptExample.java
```

`ReceiptExample.java`:

```java
package com.example.billing;

import java.math.BigDecimal;

public final class ReceiptExample {
    private ReceiptExample() {
    }

    public static void main(String[] args) {
        // @start region=create
        Receipt receipt = ReceiptService.create(
                "ACME",
                new BigDecimal("125.00")
        );
        System.out.println(receipt.amount() + " " + receipt.currency());
        // @end region=create
    }
}
```

In `ReceiptService.java`, Javadoc references the example:

```java
/**
 * Service for creating receipts.
 *
 * <p>Example:</p>
 * {@snippet class=ReceiptExample region=create}
 */
```

The version 1 contract can be summarized as:

| Element | Contract |
| --- | --- |
| Method | `create(String, BigDecimal)` |
| Result | `Receipt` with currency USD |
| `customerId` | Must not be null or blank; preserves leading/trailing whitespace if non-blank |
| `amount` | Must not be null and must be greater than 0 |
| Exceptions | `NullPointerException` for null; `IllegalArgumentException` for invalid values |

Note the whitespace detail. Version 1 preserves `" ACME "` verbatim; that is an observable behavior of the API. When a later version begins normalizing with `strip()`, that change can affect clients even if the method signature stays unchanged.

## 3. New Version: Renaming the Method and Adding a Parameter

Suppose version 2 wants the name `issue` and lets callers select the currency. At the same time, the new API normalizes `customerId` via `strip()`.

New declaration:

```java
/**
 * Creates a receipt in the specified currency.
 *
 * <p>Leading and trailing whitespace is stripped from the customer ID before saving.</p>
 *
 * @param customerId customer ID, must not be null or blank
 * @param amount amount must be greater than 0
 * @param currency currency unit, must not be null
 * @return receipt with normalized customer ID
 * @throws NullPointerException if any parameter is null
 * @throws IllegalArgumentException if customerId is blank after stripping or amount is non-positive
 * @since 2.0
 */
public static Receipt issue(
        String customerId,
        BigDecimal amount,
        Currency currency
) {
    return createInternal(customerId, amount, currency, true);
}
```

To preserve compatibility for older clients, keep `create` as an adapter. The adapter continues using USD and preserving version 1's whitespace behavior:

```java
/**
 * @deprecated Since 2.0, use
 * {@link #issue(String, BigDecimal, Currency)} to specify currency explicitly.
 * This method continues using USD and preserving customerId as before.
 */
@Deprecated(since = "2.0", forRemoval = false)
public static Receipt create(String customerId, BigDecimal amount) {
    return createInternal(
            customerId,
            amount,
            Currency.getInstance("USD"),
            false
    );
}

private static Receipt createInternal(
        String customerId,
        BigDecimal amount,
        Currency currency,
        boolean normalizeCustomerId
) {
    Objects.requireNonNull(customerId, "customerId");
    Objects.requireNonNull(amount, "amount");
    Objects.requireNonNull(currency, "currency");

    String effectiveCustomerId = normalizeCustomerId
            ? customerId.strip()
            : customerId;

    if (effectiveCustomerId.isBlank()) {
        throw new IllegalArgumentException("customerId must not be blank");
    }
    if (amount.signum() <= 0) {
        throw new IllegalArgumentException("amount must be positive");
    }
    return new Receipt(effectiveCustomerId, amount, currency);
}
```

Here, the legacy adapter keeps the old name, parameters, and old behavior. The new method delivers the new feature and normalizes customer IDs. Retaining the adapter gives clients a migration window; it also requires testing because a buggy adapter can silently alter behavior for legacy callers.

### 3.1. When Should You Keep an Adapter?

Keep the old method if the library has external clients and compatibility policy requires a transition period. An adapter should:

- Call shared core logic so two implementations do not gradually diverge.
- Preserve legacy behavior when compatibility guarantees require it.
- Carry a `@Deprecated` annotation and Javadoc `@deprecated` tag explaining the replacement API.
- Link directly to the new method via `{@link}`.
- Have tests proving the adapter still behaves per the legacy contract.

If the old method cannot be maintained safely or keeping it causes severe confusion, treat its removal as a breaking change, document it clearly in release notes, and bump the major version according to project versioning policy.

### 3.2. Using `@Deprecated` Properly

`@Deprecated(since = "2.0", forRemoval = false)` marks an API as no longer recommended. `forRemoval = false` indicates there is currently no intent to remove it. Once removal in a future release is planned, set `forRemoval = true` and state the timeline/roadmap in documentation.

Javadoc `@deprecated` should explain why, the version deprecation started, and the replacement method. Include a `{@link}` to the new API. Annotation and tag belong together so the compiler, IDE, and API docs display consistent information.

## 4. How Do Method Renames and Signature Changes Impact Callers?

Renaming a method, changing parameter types, or adding/removing parameters normally produces a new method signature. Clients compiled from older source will fail to find the old declaration if removed. Previously compiled binaries may also fail to link against the new library.

| Change | Source client | Pre-compiled binary client | Required action |
| --- | --- | --- | --- |
| Rename `create` to `issue` and delete `create` | Fails to compile if still calling `create` | May throw `NoSuchMethodError` linking old method | Keep adapter or ship documented breaking change |
| Add a parameter to `create` | Old call fails signature check | Old method lacks matching descriptor | Keep old overload if compatibility is needed |
| Change parameter type `BigDecimal` to `long` | Must update call sites and data | Old descriptor no longer exists | Add overload/adapter if convertible |
| Change return type | May break assignments or call sites | Changes method descriptor; old binaries may fail to link | Introduce a new method name or plan migration |
| Rename parameter only (`customerId` to `accountId`) | Positional calls still compile | No impact on old binaries | Update `@param` and examples; check reflection parameter names if used |
| Only add an overload | Usually compiles, yet can make some calls ambiguous on recompile | Old binary keeps calling the overload resolved at compile time | Check calls passing `null`, lambdas, or method references |

Java does not allow overloading based solely on return type. When changing a return type, you cannot keep two methods with the same name and parameter list just to serve old and new clients.

### 4.1. Source Compatibility vs. Binary Compatibility

These two concepts are distinct:

- **Source compatibility:** whether existing client source code can recompile against the new library version without edits.
- **Binary compatibility:** whether already-compiled client `.class` files can still link and run against the new library version.

For example, adding an overload usually preserves binary compatibility because method calls were already resolved at compile time. Yet when recompiling source, the new overload can introduce ambiguity at a call site. Conversely, removing an old public method can break pre-compiled binaries when the JVM attempts to link the referenced method.

The JLS specifies binary evolution rules in Chapter 13. For libraries distributed to external clients, check both forms of compatibility rather than running only tests within the library repository.

### 4.2. Updating `@param` and `@return`

When a signature changes, review every tag:

```java
/**
 * Creates a receipt in the specified currency.
 *
 * @param customerId customer ID after stripping leading and trailing whitespace
 * @param amount amount must be greater than 0
 * @param currency currency used for the receipt
 * @return receipt containing normalized customer ID, amount, and currency
 */
public static Receipt issue(
        String customerId,
        BigDecimal amount,
        Currency currency
) {
    // ...
}
```

If you rename a parameter in source, update the name in `@param`. If you add a parameter, add its matching `@param`. If the return type changes from `void` to a value, add `@return`; if a method becomes `void`, remove the stale `@return` tag.

DocLint catches mismatched parameter names and missing `@param` or `@return` tags within its check scope. However, it cannot judge whether a parameter description still reflects business semantics; the API author must review the prose.

## 5. Synchronizing Exception Contracts

Exceptions are a central part of how clients interact with an API. When implementation changes exception conditions, update all of the following together:

- `throws` clause if it is a checked exception.
- Javadoc `@throws` explaining the trigger conditions.
- Tests asserting exception types and trigger conditions.
- Examples or error-handling guidance if clients must adapt.

### 5.1. Checked Exceptions vs. Unchecked Exceptions

**Checked exceptions** are enforced by the compiler. If a call can throw a checked exception, callers must catch it or declare it in their own `throws` clause. **Unchecked exceptions** like `IllegalArgumentException` and `NullPointerException` do not need declaration for the compiler to accept a call.

This leads to two observations:

1. Adding a checked exception to `throws` can break source compatibility because callers do not yet catch or declare the new exception.
2. Changing a `throws` clause does not break binary linkage; the JLS states that changes to `throws` clauses do not break binary compatibility because checking occurs at compile time. Still, runtime behavior changes if the implementation begins throwing a new exception.

Unchecked exceptions are not compiler-checked, yet when part of the API contract they should still be documented with `@throws` and tested. Do not rely on DocLint to catch changes in unchecked exceptions; the tool cannot infer full runtime behavior from a method body.

### 5.2. Example: Adding a Checked Exception

Suppose the new version adds writing a receipt to a file:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

/**
 * Writes a receipt to the target file.
 *
 * @param receipt receipt to write
 * @param destination target file path
 * @throws NullPointerException if receipt or destination is null
 * @throws IOException if writing fails
 */
public static void write(
        Receipt receipt,
        Path destination
) throws IOException {
    Objects.requireNonNull(receipt, "receipt");
    Objects.requireNonNull(destination, "destination");
    Files.writeString(destination, receipt.toString(), StandardCharsets.UTF_8);
}
```

Callers must handle `IOException`:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Path;

try {
    ReceiptService.write(receipt, Path.of("receipt.txt"));
} catch (IOException e) {
    // Report storage failure or retry according to application policy.
    throw new UncheckedIOException(e);
}
```

When adding `IOException`, update `@throws` documentation, call-site examples, and tests for unwritable paths. If the API previously lacked this checked exception, adding it is a source contract change that clients must be informed about.

### 5.3. Testing Exception Types and Conditions

With JUnit Jupiter, use `assertThrows` to verify the exact exception:

```java
package com.example.billing;

import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class ReceiptServiceTest {
@Test
void issueRejectsBlankCustomerId() {
    assertThrows(
            IllegalArgumentException.class,
            () -> ReceiptService.issue(
                    "   ",
                    new BigDecimal("10.00"),
                    Currency.getInstance("USD")
            )
    );
}

@Test
void issueRejectsNullCurrency() {
    assertThrows(
            NullPointerException.class,
            () -> ReceiptService.issue(
                    "ACME",
                    new BigDecimal("10.00"),
                    null
            )
    );
}

@Test
void issueRejectsNonPositiveAmount() {
    assertThrows(
            IllegalArgumentException.class,
            () -> ReceiptService.issue(
                    "ACME",
                    BigDecimal.ZERO,
                    Currency.getInstance("USD")
            )
    );
}
}
```

If an exception message is part of a published contract, test the message explicitly. If the message is purely for internal diagnostics, avoid locking tests to exact wording, which turns wording edits into unnecessary breaking changes.

### 5.4. Testing Behavior When Retaining a Legacy Method

A legacy adapter needs dedicated tests proving it preserves pre-migration behavior:

```java
@SuppressWarnings("deprecation")
@Test
void deprecatedCreatePreservesLegacyCustomerId() {
    Receipt receipt = ReceiptService.create(
            " ACME ",
            new BigDecimal("10.00")
    );

    assertEquals(" ACME ", receipt.customerId());
    assertEquals("USD", receipt.currency().getCurrencyCode());
}

@Test
void issueNormalizesCustomerId() {
    Receipt receipt = ReceiptService.issue(
            " ACME ",
            new BigDecimal("10.00"),
            Currency.getInstance("USD")
    );

    assertEquals("ACME", receipt.customerId());
}
```

These two tests highlight the intentional behavioral difference between the old and new APIs. If the legacy adapter accidentally invokes the new normalization logic, tests catch the regression immediately.

## 6. Updating Javadoc, Links, and Examples After API Changes

When a method changes, search for every site referencing the old signature:

- `{@link #create(String, BigDecimal)}` and `@see`.
- External snippets calling `ReceiptService.create(...)`.
- Inline or hybrid snippets.
- `@param`, `@return`, `@throws`.
- READMEs, package docs, migration guides, and test fixtures.

New Javadoc can link to both the replacement API and the adapter:

```java
/**
 * Service for creating receipts.
 *
 * <p>To choose a currency, use
 * {@link #issue(String, BigDecimal, Currency)}.
 * Legacy API {@link #create(String, BigDecimal)} is retained to support
 * migrating clients.</p>
 */
public final class ReceiptService {
    // ...
}
```

### 6.1. Updating the External Snippet

After switching the example from `create` to `issue`, update the snippet file at the same time:

```java
package com.example.billing;

import java.math.BigDecimal;
import java.util.Currency;

public final class ReceiptExample {
    private ReceiptExample() {
    }

    public static void main(String[] args) {
        // @start region=issue
        Receipt receipt = ReceiptService.issue(
                "ACME",
                new BigDecimal("125.00"),
                Currency.getInstance("USD")
        );
        System.out.println(receipt.amount() + " " + receipt.currency());
        // @end region=issue
    }
}
```

If Javadoc still references `region=create` while the file only has `region=issue`, Javadoc reports a missing region. If the file still has the old region calling a removed method, Javadoc can extract it without catching the compile error. Including the snippet file in compilation catches the second mistake.

### 6.2. Compiling the API and External Snippet Together

With Section 2's package layout, the following commands compile the API source and example:

```bash
mkdir -p build/example-classes

javac --release 18 -encoding UTF-8 -d build/example-classes \
  src/main/java/com/example/billing/Receipt.java \
  src/main/java/com/example/billing/ReceiptService.java \
  src/main/java/com/example/billing/snippet-files/ReceiptExample.java

java -cp build/example-classes com.example.billing.ReceiptExample
```

When the API changes signature, the compiler reports if the example still calls the old method or passes too few arguments. This is an actual source check; generating Javadoc alone cannot replace it.

### 6.3. Running Javadoc and DocLint

```bash
javadoc --release 18 \
  -encoding UTF-8 \
  -docencoding UTF-8 \
  -Xdoclint:all -Werror \
  --source-path src/main/java \
  -d build/docs \
  com.example.billing
```

DocLint catches problems such as:

- `@param` no longer matching parameter names.
- Missing `@param` or `@return` in checked comments.
- `{@link}` pointing to a removed method or type.
- `@throws` naming an invalid type or incomplete declaration docs per DocLint rules.

DocLint does not prove exception descriptions match the implementation. Only runtime tests verify the actual conditions and exception types thrown by a method.

## 7. Structuring Checks So Examples Never Drift from the API

A practical strategy should maintain distinct verification layers:

| Verification layer | Purpose | Tooling |
| --- | --- | --- |
| Compile API | API source is valid and free of type errors. | `javac`, Maven Compiler, or Gradle Java Plugin |
| Compile snippets | Every external snippet advertised as Java compiles. | `javac` or a dedicated build source set |
| Unit tests | Normal, boundary, and exception behavior matches contract. | JUnit Jupiter |
| Example smoke tests | Runnable examples actually execute properly. | `java` or an example execution task |
| Javadoc/DocLint | Tags, links, snippet regions, and markup are valid. | `javadoc -Xdoclint:all -Werror` |
| API compatibility | Detect public API changes impacting old clients. | Revapi or equivalent tool |

External snippets in `snippet-files` are not automatically part of a source set compiled by Maven or Gradle. Configure the build to include them in compile/test steps, or mirror the exact calls in dedicated test sources. Without that step, snippets can break while Javadoc still produces HTML.

### 7.1. API Compatibility Checker

For public libraries, add a tool comparing the current API against a released artifact. The Revapi Maven Plugin checks API changes during the build and lets you configure acceptable compatibility policies. A verification command can be invoked in the pipeline:

```bash
./mvnw -B -ntp verify revapi:check
```

Configure the baseline artifact and Revapi severity policy according to your project's versioning rules. An API change may be permitted in a major release; the key is making CI explicit about which changes are accepted and why.

An API compatibility checker does not replace client compilation, behavioral tests, Javadoc, or migration guides. It focuses on structural API diffs and tool-supported compatibility rules.

## 8. Pull Request Workflow for Handling an API Change

When changing a method, parameters, or exceptions, follow this order:

1. **Record the old contract.** Note the signature, return type, exceptions, boundary values, and observable behavior.
2. **Assess compatibility impact.** Evaluate source, binary, and behavioral compatibility; decide whether overloads or deprecated adapters are needed.
3. **Update the API.** Define the new method name, parameters, return type, and validation.
4. **Update Javadoc.** Synchronize descriptions, `@param`, `@return`, `@throws`, `@deprecated`, `@since`, and links.
5. **Update examples.** Update inline/external snippets and API calls in READMEs or guides.
6. **Update tests.** Test the new API, legacy adapters, exceptions, and behavioral changes.
7. **Compile examples.** Include external snippets in compile/test steps to catch stale calls or wrong types.
8. **Generate Javadoc.** Enable DocLint and enforce project warning policy.
9. **Check API diff.** Run Revapi or an equivalent tool if the library has external clients.
10. **Write migration notes.** State the old API, new API, semantic differences, and deprecation/removal timeline.

### Review Checklist

- [ ] All call sites in sources and tests use the new signature.
- [ ] No `{@link}` or `@see` points to a removed method.
- [ ] `@param` names match parameter names.
- [ ] `@return` description matches the result type and semantics.
- [ ] `@throws` documents key exceptions and their trigger conditions.
- [ ] New checked exceptions are handled at callers and in examples.
- [ ] Contractually significant unchecked exceptions are documented and tested.
- [ ] External snippets were compiled, not merely extracted by Javadoc.
- [ ] Deprecated adapters have tests verifying legacy behavior.
- [ ] Source/binary compatibility impact has been evaluated.
- [ ] Release notes / migration guide document behavioral changes.
- [ ] Javadoc/DocLint and API compatibility checks pass.

## 9. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Changing only the method implementation | Snippets and links still call the old method | Search all call sites, links, and reference docs |
| Running only Javadoc | External snippets can still be extracted even when calling removed methods | Compile snippets in CI |
| Updating only `@param` | Prose descriptions, `@return`, or exceptions may now be wrong | Audit the entire method contract |
| Deleting the old method immediately on rename | Client sources fail to compile; old binaries may fail linkage | Retain a deprecated adapter when migration is needed |
| Adapter calls new method yet accidentally alters old behavior | Old clients still compile while outputs change | Write dedicated tests for adapter behavior |
| Assuming `throws` is part of the binary descriptor | Misjudging compatibility type | Distinguish compile-time checking from binary compatibility |
| Omitting unchecked exceptions because the compiler does not enforce them | Callers miss critical failure conditions | Document `@throws` and test them |
| Treating DocLint as semantic verification | Docs may be syntactically valid yet behaviorally wrong | Cross-check Javadoc against tests and implementation |
| Adding an overload without checking source call sites | Calls can become ambiguous on recompile | Compile sample clients and check `null`/lambda/method references |

## 10. Official References

- [Java Language Specification, Chapter 13 — Binary Compatibility (JDK 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-13.html): impact of method renames, parameter type changes, return types, overloads, and `throws` clauses on existing binaries.
- [Java Language Specification, Chapter 11 — Exceptions (JDK 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-11.html): checked exceptions, unchecked exceptions, and compile-time exception checking.
- [Javadoc Documentation Comment Specification for the Standard Doclet (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): rules for `@param`, `@return`, `@throws`, `@deprecated`, `{@link}`, and documentation comments.
- [Deprecated (Java SE 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Deprecated.html): meaning of `since` and `forRemoval`, and recommendation to link to the replacement API.
- [Revapi Maven Plugin](https://revapi.org/revapi-maven-plugin/index.html): checking API changes in Maven builds.
- [How to Write Doc Comments for the Javadoc Tool](https://www.oracle.com/java/technologies/javase/writing-doc-comments.html): guidance on writing method descriptions, `@throws`, and migration text for deprecated APIs.

**Key Takeaway:** When an API changes, update declarations, Javadoc, examples, tests, and migration guides together. The compiler verifies signatures; tests verify behavior and exceptions; Javadoc/DocLint verify links and tags; API compatibility checkers assess impact on released clients. Retain deprecated adapters when a compatibility path is needed and test them separately to ensure they do not unintentionally alter the legacy contract.
