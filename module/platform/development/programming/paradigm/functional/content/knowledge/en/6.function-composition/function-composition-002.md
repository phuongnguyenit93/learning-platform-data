# Composition Direction and How to Read a Chain of Transformations

Imagine a raw order that needs to pass through four steps: **normalize product code → validate and convert data types → calculate price → create display line**. We can write four nested calls or connect them into a single function. Both are *function composition*, yet how we **read the order**, **check types at boundaries**, and **understand when functions actually execute** is very easy to get wrong.

Specifically, Java has both `Function.andThen` and `Function.compose`:

```java
f.andThen(g)  // Execute f first, then g.
f.compose(g)  // Execute g first, then f.
```

They are **not two interchangeable names**. Learning the right composition direction helps us read pipelines from input data to result, refactor without reversing processing steps, and place errors where they belong.

This lesson belongs to the **Function Composition** chapter of the **`FUNCTIONAL_PROGRAMMING`** module, on the path to learning functional thinking at the language-model level: *pure functions*, immutable data, higher-order functions, composition, recursion, *lazy evaluation*, side effects, and concepts like Functor/Monad. The content uses **Java 17** for illustration while keeping the general model applicable across many languages.

The focus is not turning every method into a long lambda chain. The focus is **reading the value flow accurately, knowing composition direction, seeing error boundaries, and choosing a presentation clear enough for others to maintain**.

## 1. Learning Objectives

After this lesson, you can:

- Explain the meaning of the notation `g ∘ f` and why `f` must be executed **before** `g`.
- Accurately distinguish `f.andThen(g)` and `f.compose(g)` in Java, even when transformation order affects the outcome.
- Trace a pipeline `A → B → C → D` by **values and types at each step**.
- Convert nested calls into an `andThen` chain and back into `compose` without reversing execution order.
- Use `Function.identity()`, `andThen`, `compose`, and method references to build named transformation chains.
- Interpret the **identity** and **associativity** laws of composition, along with preconditions when applying them to refactor Java code.
- Distinguish direct function composition from `Stream.map`, `Optional.map`, `Optional.flatMap`, and `CompletableFuture.thenCompose`.
- Explain why a pipeline does not automatically become pure if a callback reads state, writes logs, or performs I/O.
- Design input error handling without turning errors into an unexplained empty value.
- Write a Java 17 program along with JUnit 5 tests confirming **both expression directions yield the same transformation order**.

## 2. Composition Is Chaining Transformations Into One Transformation

Suppose there are two functions:

\[
f:A\rightarrow B
\]

\[
g:B\rightarrow C
\]

The output of `f` has type `B`, matching the input of `g`. We create a new function:

\[
g\circ f:A\rightarrow C
\]

with the definition:

\[
(g\circ f)(x)=g(f(x))
\]

**Crucial point:** we **write** `g ∘ f` but **execute** `f` first, then `g`.

Concrete example:

```java
import java.util.function.Function;

Function<String, String> strip = String::strip;
Function<String, Integer> length = String::length;
```

With the string `"  BOOK  "`:

```text
"  BOOK  "
    │ strip
    ▼
"BOOK"
    │ length
    ▼
4
```

In mathematical notation:

\[
length\circ strip
\]

In Java, we can write:

```java
Function<String, Integer> pipeline =
        strip.andThen(length);

System.out.println(
        pipeline.apply("  BOOK  ")
); // 4
```

Or express it with `compose`:

```java
Function<String, Integer> samePipeline =
        length.compose(strip);
```

Both construct **the same value-processing order**:

```text
Input → strip → length → result
```

### 2.1. Three Orders That Must Not Be Conflated

| Concept | Meaning |
| --- | --- |
| **Order written in mathematical notation** | `g ∘ f` |
| **Execution order on data** | `f` then `g` |
| **Order written with `andThen`** | `f.andThen(g)` |
| **Order written with `compose`** | `g.compose(f)` |

This is one of the most common sources of confusion when moving from mathematical expressions to Java.

## 3. `andThen`: Reading From Left to Right

Given:

```java
Function<Integer, Integer> addThree =
        x -> x + 3;

Function<Integer, Integer> doubleValue =
        x -> x * 2;
```

`andThen` gives us:

```java
Function<Integer, Integer> firstAddThenDouble =
        addThree.andThen(doubleValue);

int result = firstAddThenDouble.apply(4);

System.out.println(result); // 14
```

Step by step:

```text
Input: 4

Step 1: addThree(4) = 7
Step 2: doubleValue(7) = 14

Output: 14
```

Reading the method name is very direct:

> “Do the current work, **then** do the next work.”

If `f:A→B` and `g:B→C`, then:

```java
f.andThen(g)
```

returns a `Function<A,C>`. When `apply(x)` is called, it is equivalent in value to `g.apply(f.apply(x))` on valid domains.

### 3.1. `andThen` Does Not Force Keeping the Same Type

For example:

```java
Function<String, Integer> countLetters =
        String::length;

Function<Integer, Boolean> isEven =
        number -> number % 2 == 0;

Function<String, Boolean> hasEvenLength =
        countLetters.andThen(isEven);
```

Type path:

```text
String --countLetters--> Integer --isEven--> Boolean
```

Java checks type compatibility at compile time. If the next step requires a type that the previous step cannot supply, we must replace one of the steps or add a real transformation — do not use `Object` and arbitrary casts to hide modeling flaws.

### 3.2. Splitting Long Pipelines by Domain Name

```java
Function<String, String> strip = String::strip;

Function<String, String> uppercase =
        text -> text.toUpperCase(java.util.Locale.ROOT);

Function<String, Integer> length = String::length;

Function<String, Integer> pipeline =
        strip.andThen(uppercase).andThen(length);
```

This can be read as:

```text
String input
    → strip
    → uppercase
    → length
    → Integer output
```

If a chain grows long, name the **business step** or a **group of steps sharing one contract** rather than keeping everything in a single expression of over ten calls.

## 4. `compose`: Reading by “Outer Function” Structure

With the same two functions:

```java
Function<Integer, Integer> addThree =
        x -> x + 3;

Function<Integer, Integer> doubleValue =
        x -> x * 2;
```

`compose` reads as:

> “Before calling the current function, run the passed-in function.”

```java
Function<Integer, Integer> firstDoubleThenAdd =
        addThree.compose(doubleValue);

System.out.println(
        firstDoubleThenAdd.apply(4)
); // 11
```

Step by step:

```text
Input: 4

Step 1: doubleValue(4) = 8
Step 2: addThree(8) = 11

Output: 11
```

By definition:

```text
addThree.compose(doubleValue)
    = x -> addThree(doubleValue(x))
```

### 4.1. Do Not Invert `compose` Because of Left-to-Right Reading

In Java:

```java
f.compose(g)
```

does **not** mean “`f` then `g`”. It means “`g` then `f`”.

Whereas:

```java
f.andThen(g)
```

means “`f` then `g`”.

Illustration table with `x=4`:

| Expression | First step | Next step | Result |
| --- | --- | --- | ---: |
| `addThree.andThen(doubleValue)` | `4+3=7` | `7×2` | **14** |
| `addThree.compose(doubleValue)` | `4×2=8` | `8+3` | **11** |
| `doubleValue.andThen(addThree)` | `4×2=8` | `8+3` | **11** |
| `doubleValue.compose(addThree)` | `4+3=7` | `7×2` | **14** |

This example is deliberately chosen to prove **order affects the result**. If we only picked two functions that both add constants, two expressions might accidentally yield the same value, making a directional misunderstanding hard to detect.

## 5. Two Directionally Equivalent Ways to Write

Suppose:

\[
f:A\rightarrow B,\quad
g:B\rightarrow C,\quad
h:C\rightarrow D
\]

We want to run **`f` then `g` then `h`**.

Reading forward along the data flow:

```java
f.andThen(g).andThen(h)
```

Reading by outer-wrapping functions:

```java
h.compose(g).compose(f)
```

Nested invocation:

```java
h.apply(g.apply(f.apply(input)))
```

All share the exact same value path:

```mermaid
flowchart LR
    A["A: input"] -->|"f"| B["B"]
    B -->|"g"| C["C"]
    C -->|"h"| D["D: output"]
```

### 5.1. Memory Rules

- **`andThen`:** write steps **in execution order**.
- **`compose`:** the outer-calling function sits **on the left**, so looking at a `compose` chain usually requires going **from right to left** to find the first step that runs.
- **Mathematical notation `h ∘ g ∘ f`:** applies the function on the **right** first.

Do not force this convention into a universal rule for every API named “compose”. Other libraries may define their own interfaces; always read **the contract of the specific method**.

## 6. Composition Direction Is Determined by Types

A common mistake is choosing order by intuition without inspecting **output and input types**.

Suppose:

```text
normalize: RawSale        → NormalizedSale
parse:     NormalizedSale → Sale
price:     Sale           → PricedSale
render:    PricedSale     → ReceiptRow
```

Valid data path:

```text
RawSale
   --normalize-->
NormalizedSale
   --parse-->
Sale
   --price-->
PricedSale
   --render-->
ReceiptRow
```

If someone tries to change it to:

```text
RawSale --price--> ...
```

it no longer type-checks: `price` takes `Sale`, not `RawSale`.

### 6.1. Type Tracing Table

| Step | Input type | Return type | Questions to ask |
| --- | --- | --- | --- |
| `normalize` | `RawSale` | `NormalizedSale` | Are spaces stripped and SKU normalized? |
| `parse` | `NormalizedSale` | `Sale` | Are quantity, price, and SKU valid? |
| `price` | `Sale` | `PricedSale` | Could multiplication overflow? |
| `render` | `PricedSale` | `ReceiptRow` | Does the display string accurately reflect the amount? |

A **type + meaning** diagram is usually more helpful than a list of unnamed `map` operators.

### 6.2. Type Compatibility Does Not Equal Semantic Compatibility

Two functions with the same type `Function<Long,Long>` can still carry different meanings:

```text
discountAmount: subtotal → discount amount
applyDiscount: subtotal  → remaining amount
shippingFee: afterDiscount → shipping fee
```

The compiler may accept composing some functions because all are `long`, yet **the business logic can be wrong** if passing a **discount amount** to a function expecting **amount after discount**.

When units are easily confused, create domain types like `SubtotalVnd`, `DiscountVnd`, `PayableVnd`, or wrapper records so the compiler helps catch mistakes.

## 7. When Is a Function Chain Built vs. When Does It Run?

Consider:

```java
Function<String, String> strip = String::strip;

Function<String, Integer> count =
        String::length;

Function<String, Integer> pipeline =
        strip.andThen(count);
```

The line building `pipeline` only **creates a callable behavior object**; it has no input string to process yet.

Only when:

```java
int answer = pipeline.apply("  BOOK  ");
```

are `strip` and `count` actually applied to concrete data.

### 7.1. Composition Differs From Memoization

```java
int first = pipeline.apply("  BOOK  ");
int second = pipeline.apply("  BOOK  ");
```

Both calls execute the corresponding logic on the input, unless you **explicitly design caching** inside a callback or at another boundary. `Function.andThen` and `Function.compose` do not promise that results are cached for reuse.

### 7.2. Composition Also Does Not Mean Parallel Execution

A `Function<A,D>` created from `f`, `g`, `h` represents **sequential data dependencies**. `g` needs the result of `f`; `h` needs the result of `g`.

Having multiple method references does not automatically distribute work across threads. Asynchronous processing requires a different abstraction and clear contract, such as `CompletableFuture` or an executor.

## 8. How to Read Backward From Result to Source

During code review, people often spot a wrong value at the end of a pipeline. An effective technique is **tracing backward along the type flow** to locate where data could go wrong:

```text
Wrong ReceiptRow
   ▲
Which PricedSale did render receive?
   ▲
From which Sale did price compute amount?
   ▲
From which NormalizedSale did parse create Sale?
   ▲
Which initial RawSale did normalize receive?
```

This is an **investigation approach**, not the execution direction. The program still runs **from input data to result**, while the debugger can trace backward from output to source.

### 8.1. Two Questions to Ask at Every Edge

1. **Type/value:** What exact value does the preceding step return?
2. **Contract:** What invariants does the next step assume already hold?

For instance, `parse` might assume SKU has already been uppercased by `normalize`. If a caller invokes `parse` directly on unnormalized data, we must know whether `parse` still checks the SKU itself. A safe pipeline should not rely on hidden assumptions that data types do not express.

### 8.2. Domain Names Are Easier to Read Than `f`/`g`

In mathematical explanations, short `f`, `g`, and `h` suffice. In real codebases, prefer:

```java
normalizeInput
parseValidatedSale
calculateLineAmount
toReceiptRow
```

If step names are `process`, `handle`, `map1`, and `map2`, code may be brief, but readers must open multiple functions to see where data is going.

## 9. A Complete Java 17 Program

We build a pipeline processing **one transaction line** from raw data to a record used for display.

Example input:

```text
RawSale(
    sku = " book ",
    quantity = " 2 ",
    unitPriceVnd = "100000"
)
```

Expected result:

```text
ReceiptRow(
    sku = "BOOK",
    quantity = 2,
    amountVnd = 200000,
    text = "BOOK x2 = 200000 VND"
)
```

### 9.1. Designing Each Step's Contract

- `normalize`: trim leading/trailing whitespace, uppercase SKU with `Locale.ROOT`.
- `parse`: convert strings to numbers, validate SKU and value domains.
- `calculate`: multiply quantity by unit price using `Math.multiplyExact`.
- `render`: produce display record **without printing to stdout**.

The functions operate solely on the data they receive. Writing to the screen is a side effect in `main`, outside the core.

### 9.2. Standalone Source Code

Save as `CompositionDirectionDemo.java`:

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.function.Function;

public final class CompositionDirectionDemo {

    private CompositionDirectionDemo() {}

    // ---------------------------------------------------------
    // 1. Data types and invariants for each stage.
    // ---------------------------------------------------------

    public record RawSale(
            String sku,
            String quantity,
            String unitPriceVnd
    ) {
        public RawSale {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(quantity, "quantity");
            Objects.requireNonNull(
                    unitPriceVnd, "unitPriceVnd"
            );
        }
    }

    public record NormalizedSale(
            String sku,
            String quantityText,
            String priceText
    ) {
        public NormalizedSale {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(
                    quantityText, "quantityText"
            );
            Objects.requireNonNull(
                    priceText, "priceText"
            );
        }
    }

    public record Sale(
            String sku,
            int quantity,
            long unitPriceVnd
    ) {
        public Sale {
            Objects.requireNonNull(sku, "sku");

            if (!sku.matches("[A-Z][A-Z0-9_-]{0,15}") ||
                    quantity <= 0 ||
                    unitPriceVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid sale"
                );
            }
        }
    }

    public record PricedSale(
            String sku,
            int quantity,
            long amountVnd
    ) {
        public PricedSale {
            Objects.requireNonNull(sku, "sku");

            if (quantity <= 0 || amountVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid priced sale"
                );
            }
        }
    }

    public record ReceiptRow(
            String sku,
            int quantity,
            long amountVnd,
            String text
    ) {
        public ReceiptRow {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(text, "text");

            if (sku.isBlank() ||
                    quantity <= 0 ||
                    amountVnd < 0L ||
                    text.isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid receipt row"
                );
            }
        }
    }

    // ---------------------------------------------------------
    // 2. Named transformations based solely on values.
    // ---------------------------------------------------------

    public static NormalizedSale normalize(RawSale raw) {
        Objects.requireNonNull(raw, "raw");

        return new NormalizedSale(
                raw.sku().strip().toUpperCase(Locale.ROOT),
                raw.quantity().strip(),
                raw.unitPriceVnd().strip()
        );
    }

    public static Sale parse(NormalizedSale normalized) {
        Objects.requireNonNull(normalized, "normalized");

        int quantity = Integer.parseInt(
                normalized.quantityText()
        );

        long price = Long.parseLong(
                normalized.priceText()
        );

        return new Sale(
                normalized.sku(),
                quantity,
                price
        );
    }

    public static PricedSale calculate(Sale sale) {
        Objects.requireNonNull(sale, "sale");

        long amount = Math.multiplyExact(
                sale.unitPriceVnd(),
                (long) sale.quantity()
        );

        return new PricedSale(
                sale.sku(),
                sale.quantity(),
                amount
        );
    }

    public static ReceiptRow render(PricedSale priced) {
        Objects.requireNonNull(priced, "priced");

        String display =
                priced.sku() +
                " x" + priced.quantity() +
                " = " + priced.amountVnd() +
                " VND";

        return new ReceiptRow(
                priced.sku(),
                priced.quantity(),
                priced.amountVnd(),
                display
        );
    }

    // ---------------------------------------------------------
    // 3. Read forward along data flow with andThen.
    // ---------------------------------------------------------

    public static Function<RawSale, ReceiptRow>
    pipelineAndThen() {

        Function<RawSale, NormalizedSale> normalizeStep =
                CompositionDirectionDemo::normalize;

        Function<NormalizedSale, Sale> parseStep =
                CompositionDirectionDemo::parse;

        Function<Sale, PricedSale> calculateStep =
                CompositionDirectionDemo::calculate;

        Function<PricedSale, ReceiptRow> renderStep =
                CompositionDirectionDemo::render;

        return normalizeStep
                .andThen(parseStep)
                .andThen(calculateStep)
                .andThen(renderStep);
    }

    // ---------------------------------------------------------
    // 4. Same execution direction, written with compose.
    // ---------------------------------------------------------

    public static Function<RawSale, ReceiptRow>
    pipelineCompose() {

        Function<RawSale, NormalizedSale> normalizeStep =
                CompositionDirectionDemo::normalize;

        Function<NormalizedSale, Sale> parseStep =
                CompositionDirectionDemo::parse;

        Function<Sale, PricedSale> calculateStep =
                CompositionDirectionDemo::calculate;

        Function<PricedSale, ReceiptRow> renderStep =
                CompositionDirectionDemo::render;

        // Read from right to left:
        // normalize -> parse -> calculate -> render
        return renderStep
                .compose(calculateStep)
                .compose(parseStep)
                .compose(normalizeStep);
    }

    // ---------------------------------------------------------
    // 5. Application invokes pipeline; stdout belongs to shell.
    // ---------------------------------------------------------

    public static void main(String[] args) {
        RawSale input = new RawSale(
                " book ",
                " 2 ",
                "100000"
        );

        ReceiptRow fromAndThen =
                pipelineAndThen().apply(input);

        ReceiptRow fromCompose =
                pipelineCompose().apply(input);

        System.out.println(fromAndThen.text());
        // BOOK x2 = 200000 VND

        System.out.println(
                fromAndThen.equals(fromCompose)
        );
        // true

        List<RawSale> source = List.of(
                input,
                new RawSale(" pen ", "1", "40000")
        );

        List<ReceiptRow> rows = source.stream()
                .map(pipelineAndThen())
                .toList();

        rows.forEach(
                row -> System.out.println(row.text())
        );
        // BOOK x2 = 200000 VND
        // PEN x1 = 40000 VND
    }
}
```

### 9.3. One Chain, Two Ways to Read

In `pipelineAndThen`:

```java
return normalizeStep
        .andThen(parseStep)
        .andThen(calculateStep)
        .andThen(renderStep);
```

The reader's eyes follow the **data from top to bottom**. Each step receives the exact type from the preceding step.

In `pipelineCompose`:

```java
return renderStep
        .compose(calculateStep)
        .compose(parseStep)
        .compose(normalizeStep);
```

The reader's eyes need to start at the **last `normalizeStep`**, then move upward.

In mathematical notation:

\[
render\circ calculate\circ parse\circ normalize
\]

All three forms run:

```text
RawSale
→ normalize
→ NormalizedSale
→ parse
→ Sale
→ calculate
→ PricedSale
→ render
→ ReceiptRow
```

### 9.4. Why Do Records Help Read the Chain?

Each type represents **a completed stage**:

- `RawSale`: holds only unvalidated strings.
- `NormalizedSale`: normalized, though numbers and SKU are not yet guaranteed valid.
- `Sale`: invariants have been verified by the constructor.
- `PricedSale`: amount has been calculated.
- `ReceiptRow`: presentation value for consumers.

A separate type per state incurs class count overhead; in a small program it can be simpler. Yet in a multi-step flow, type names help prevent **passing unvalidated data straight into pricing algorithms**.

### 9.5. Why Can Errors Still Occur?

- `parse` can throw `NumberFormatException` if numbers are invalid.
- `Sale`'s constructor can throw `IllegalArgumentException` for invalid SKU or non-positive quantity.
- `calculate` can throw `ArithmeticException` if multiplication overflows `long`.
- `render` only constructs data; it performs no I/O.

These failure cases depend on data and defined contracts, not evidence that the pipeline is silently accessing external state. However, the pipeline **does not yet model errors as data results**; a real API may need a `Result` type with specific error codes.

## 10. Reading the Pipeline With an Intermediate Values Table

With:

```java
RawSale input = new RawSale(
        " book ",
        " 2 ",
        "100000"
);
```

we have:

| Stage | Key values |
| --- | --- |
| `RawSale` | SKU `" book "`; quantity `" 2 "`; price `"100000"` |
| `normalize` | SKU `"BOOK"`; quantityText `"2"`; priceText `"100000"` |
| `parse` | SKU `"BOOK"`; quantity `2`; unitPriceVnd `100000L` |
| `calculate` | amountVnd `200000L` |
| `render` | text `"BOOK x2 = 200000 VND"` |

If the amount is 200,000 but the display line is wrong, inspect `render`. If the amount is already wrong, inspect `calculate` and the preceding `Sale` input. If the SKU is invalid, inspect `normalize` and `parse`.

**Debugging in the right direction** means looking at both **input/output types** and **boundary values**, not just counting `map` calls.

### 10.1. When a Pipeline Gets Too Long

Sometimes the clearest approach is splitting out intermediate variables:

```java
NormalizedSale normalized = normalize(raw);
Sale sale = parse(normalized);
PricedSale priced = calculate(sale);
ReceiptRow row = render(priced);
```

This is **not inferior functional style**. Each computation remains pure, and variable names allow precise breakpoints. Choose style based on pipeline length, error boundaries, and operational needs, not on having the fewest lines of code.

## 11. Two Directions Do Not Mean Two Different Execution Flows

If `f`, `g`, `h` are pure functions used on valid domains:

```java
Function<A, D> left =
        f.andThen(g).andThen(h);

Function<A, D> right =
        h.compose(g).compose(f);
```

The two `Function` values are **two potentially distinct callback objects**. Do not use:

```java
assertEquals(left, right);
```

as an equivalence test.

The contract to verify is the **result when applied to valid inputs**:

```java
assertEquals(
        left.apply(input),
        right.apply(input)
);
```

In these snippets `A`, `D`, `f`, `g`, `h`, and `input` are illustrative type/step symbols, not a standalone program.

### 11.1. Value Equivalence Differs From Implementation-Detail Equivalence

Two functions can return the same value while:

- Allocating different numbers of intermediate objects.
- Having different stack traces on error.
- Having different callback chain depths.
- Having different CPU/memory costs.
- Having different side effects if a callback violates the purity contract.

Therefore, when saying “two forms are equivalent”, specify the **level of observation**: in this lesson it means **output values and defined error paths under appropriate preconditions**, not a promise of identical bytecode.

## 12. Identity Function: Preserving the Value

The *identity* function has the form:

\[
id(x)=x
\]

Java provides:

```java
import java.util.function.Function;

Function<String, String> id =
        Function.identity();
```

For a function `f`, intuitively:

\[
id\circ f=f
\]

\[
f\circ id=f
\]

Example:

```java
Function<String, String> strip =
        String::strip;

Function<String, String> id =
        Function.identity();

String source = "  PEN  ";

System.out.println(
        id.andThen(strip).apply(source)
); // PEN

System.out.println(
        strip.andThen(id).apply(source)
); // PEN

System.out.println(
        strip.apply(source)
); // PEN
```

### 12.1. Identity Is Not a Mandatory Business Step

```java
source.stream()
        .map(Function.identity())
        .map(String::strip)
        .toList();
```

In an ordinary pipeline, `map(Function.identity())` adds no transformation. Remove it if there is no specific reason for it.

However, `Function.identity()` is useful when:

- Demonstrating composition laws.
- Supplying a default value to an API expecting a mapper.
- Configuring a generic collector or framework.
- Expressing “no transformation” behavior explicitly.

Do not equate **no transformation** with **no side effects** if other steps in the pipeline still perform I/O.

## 13. Associativity: Grouping Differently While Preserving Order

For three type-compatible functions:

\[
(h\circ g)\circ f=h\circ(g\circ f)
\]

In other words, **changing grouping parentheses** does not change the order in which `f`, `g`, `h` are applied.

Example:

```java
Function<Integer, Integer> f =
        x -> x + 2;

Function<Integer, Integer> g =
        x -> x * 3;

Function<Integer, Integer> h =
        x -> x - 4;

Function<Integer, Integer> left =
        f.andThen(g).andThen(h);

Function<Integer, Integer> grouped =
        f.andThen(g.andThen(h));

System.out.println(left.apply(5));    // 17
System.out.println(grouped.apply(5)); // 17
```

Calculation:

```text
5 → +2 = 7 → ×3 = 21 → −4 = 17
```

### 13.1. Associativity Is Not Commutativity

**Associativity** permits **changing grouping**:

```text
(f → g) → h    vs.    f → (g → h)
```

**Commutativity** permits **changing order**:

```text
f → g    vs.    g → f
```

These are **different**. With `addThree` and `doubleValue` above, swapping order produces 14 or 11.

### 13.2. Important Preconditions in Java Code

Algebraic statements apply most cleanly to **pure, deterministic functions operating on valid domains with clear value contracts**.

In real Java code, examine:

- Is `null` allowed and how do callbacks handle null?
- For which values can functions throw exceptions?
- Can arithmetic overflow occur?
- Do callbacks log, mutate state, or call I/O?
- Do they depend on the clock, default locale, randomness, or external state?

Regrouping `andThen` typically preserves callback call order, yet do not automatically assume every operational behavior or error representation stays identical across all refactorings. A value-observing test does not replace a code review of effects.

## 14. Null and Partial Functions: Composition Boundaries

A Java function may only be validly defined on a subset of inputs.

Example:

```java
Function<String, Integer> parsePositive =
        raw -> {
            int value = Integer.parseInt(raw);
            if (value <= 0) {
                throw new IllegalArgumentException(
                        "Must be positive"
                );
            }
            return value;
        };
```

This function does not return a normal value for `"abc"` or `"0"`. When composing:

```java
// The following line DOES NOT compile because strip returns String, not Integer:
// Function<String, Integer> pipeline = String::strip;
```

The commented line **intentionally illustrates a type mistake**: `String::strip` returns `String`, not `Integer`. The right way:

```java
Function<String, String> strip =
        String::strip;

Function<String, Integer> parsed =
        strip.andThen(parsePositive);
```

When calling `parsed.apply(" abc ")`, an exception originates from `parsePositive`. `andThen` **does not automatically catch, convert, or accumulate errors**.

### 14.1. Do Not Automatically Turn Every Error Into an Empty Value

If parse errors have business meaning, clearly distinguish:

- Malformed string.
- Negative or zero number.
- Value exceeding `int` range.
- Missing data.
- I/O source failure (if an external adapter exists).

Avoid using:

```java
try {
    return Optional.of(parse(raw));
} catch (Exception error) {
    return Optional.empty();
}
```

and assuming every error is equivalent to “not found”. A composable pipeline is only easy to use when **error semantics are not sacrificed for shorter syntax**.

### 14.2. A Named Result Type When Errors Must Be Distinguished

We can model:

```java
sealed interface ParseOutcome
        permits Parsed, InvalidInput {}

record Parsed(int value)
        implements ParseOutcome {}

record InvalidInput(String reason)
        implements ParseOutcome {}
```

This is a standalone example of a **sum type** in Java 17. When using it, branch on the result type rather than catching all exceptions and coercing them into Optional.

If a codebase has many error-handling pipelines, a `Result<T,E>` or `Either<E,T>` can support specialized `map` and `flatMap` operations. **JDK 17 has no standard generic `Result`**, so an application or library type must be declared explicitly.

## 15. Where Are Function Composition and Stream Pipelines Similar?

A chain:

```java
Function<String, String> f = String::strip;

Function<String, String> g =
        s -> s.toUpperCase(java.util.Locale.ROOT);

List<String> result = List.of(" book ", " pen ").stream()
        .map(f)
        .map(g)
        .toList();
```

Can be written nearly equivalently in value semantics when callbacks are pure:

```java
List<String> result = List.of(" book ", " pen ").stream()
        .map(f.andThen(g))
        .toList();
```

For each processed string:

```text
input → f → g → output
```

### 15.1. Yet It Does Not Necessarily Process All of `f` Before All of `g`

A Stream pipeline:

```java
stream.map(f).map(g).toList()
```

**does not inherently mean**:

```text
Run f on all elements.
Wait until all finish.
Then run g on all elements.
```

A Stream can traverse element-by-element and execute steps sequentially when the terminal operation consumes elements. With lazy intermediate operations, building the pipeline does not execute immediately.

Hence, **step order within one element** and **element consumption order** are two separate axes.

### 15.2. Stream Callbacks Must Not Be Used as Mandatory Write Commands

Anti-pattern:

```java
long count = names.stream()
        .map(name -> {
            auditStore.save(name);  // Hidden business effect.
            return name.strip();
        })
        .count();
```

This is an illustration with application-provided `names` and `auditStore`. In a pipeline where `count` can be derived from source size, the implementation may not invoke the mapper as the author expects.

Even when `map` is invoked, retries, short-circuiting, or parallelism can make effect contracts unclear. Organize **pure transformations** to produce values, then execute **intentional side effects in the shell** with appropriate error/transaction handling.

### 15.3. When Can Two Forms Not Be Considered Equivalent?

Exercise caution if:

- `f` or `g` has side effects.
- Callbacks depend on call order/frequency.
- The Stream source is mutated concurrently.
- The pipeline uses `limit`, `findFirst`, or an optimized terminal like `count`.
- Exception handling differs between variants.

Equivalence should be stated **within specific input domains, value semantics, and constraints**.

## 16. `Optional.map`: Composing in a “Present or Absent” Context

An `Optional<T>` is not a plain `T`. It represents that a value may be absent.

```java
Optional<String> input =
        Optional.of(" book ");

Optional<Integer> length =
        input.map(String::strip)
             .map(String::length);

System.out.println(length); // Optional[4]
```

Steps correspond to transforming the value when present; if Optional is empty, mappers are not called.

### 16.1. Call Direction Remains Left to Right

```text
Optional<String>
    --map(strip)-->
Optional<String>
    --map(length)-->
Optional<Integer>
```

There is no direct `Function.compose` on `Optional`; we are using **`map` of the Optional context**. Readers can follow the same data direction, while carrying the **present/absent context** at every step.

### 16.2. Be Careful When Merging Multiple Maps Into One Function

With `Optional.map`, a mapper returning `null` turns the Optional into empty:

```java
Optional<String> result =
        Optional.of("x")
                .map(x -> (String) null);

// Optional.empty()
```

If an intermediate step returns null, these two chains:

```java
optional.map(f).map(g)
```

and:

```java
optional.map(f.andThen(g))
```

are **not always equivalent**. In the first form, `map(f)` can convert `null` into empty and **skip calling `g`**. In the second form, `g` may receive `null` from `f` and throw an exception or yield a different value.

This does not refute the composition law on contracted pure functions; it shows that **the semantics of `Optional.map` include a null rule**. When refactoring, preserve context semantics, not only compiled types.

## 17. `Optional.flatMap`: When a Step Already Returns Optional

Suppose:

```java
Optional<String> candidate =
        Optional.of("C01");

Function<String, Optional<String>> findName =
        id -> id.equals("C01")
                ? Optional.of("Lan")
                : Optional.empty();
```

If using `map`:

```java
Optional<Optional<String>> nested =
        candidate.map(findName);
```

The result type has two Optional layers. If the goal is simply “a name or no name”, use:

```java
Optional<String> name =
        candidate.flatMap(findName);
```

Type rules:

```text
map:
    Optional<A> + (A → B)
        → Optional<B>

flatMap:
    Optional<A> + (A → Optional<B>)
        → Optional<B>
```

**`flatMap` is not a “reversed” version of `compose`.** It composes functions in a context where the next step's result is **already wrapped** in Optional, then flattens one wrapper layer according to contract.

### 17.1. Do Not Flatten If Two Wrapper Layers Have Two Real Meanings

`Optional<Optional<T>>` sometimes represents three states:

```text
Outer empty → not configured yet
Outer present + inner empty → configured, but left blank
Outer present + inner present → has a value
```

If all three states must be preserved, flattening into one Optional will **lose information**. A named sealed type is often more readable, while still preserving the meaning of all three states.

## 18. `CompletableFuture.thenApply` and `thenCompose`

An asynchronous pipeline adds a time dimension:

```java
CompletableFuture<String> id =
        CompletableFuture.completedFuture("C01");

CompletableFuture<Integer> length =
        id.thenApply(String::length);
```

`thenApply` applies a transformation to the result once the future completes successfully. It plays a `map`-like role on an asynchronous context, though it is **not pure `Function.compose`**.

If the next step is also asynchronous:

```java
CompletableFuture<CompletableFuture<String>> nested =
        id.thenApply(customerId ->
                fetchNameAsync(customerId)
        );
```

`fetchNameAsync` is an application-defined method returning `CompletableFuture<String>`. To get a single future, use:

```java
CompletableFuture<String> name =
        id.thenCompose(customerId ->
                fetchNameAsync(customerId)
        );
```

### 18.1. `thenCompose` Composes Dependency Direction, Without Guaranteeing Lifecycle

Flattening futures **does not automatically resolve**:

- Who manages the executor?
- Which thread does the callback run on?
- Is there an overall timeout or per-step timeouts?
- Does cancelling the future actually cancel underlying I/O work?
- When the first step fails, how is the error propagated?
- Can retries happen and trigger side effects multiple times?

A payment-processing program cannot use `thenCompose` as a substitute for transactions/idempotency.

### 18.2. Differences in “When Execution Happens”

| Construct | When is the transformation applied? |
| --- | --- |
| `Function.andThen/compose` | When calling `apply` on the composed function |
| `Optional.map` | Immediately upon calling map if value is present |
| `Stream.map` | When the terminal operation needs to consume the element, per Stream contract |
| `CompletableFuture.thenApply` | When the future completes normally; may run immediately if already complete |
| `CompletableFuture.thenCompose` | When the future has a result and the function returns the next future |

Do not apply a blanket claim like “map is always lazy” to every construct.

## 19. `Predicate` and `Consumer` Do Not Share the Same Composition as `Function`

### 19.1. Predicate: Combining Conditions

```java
import java.util.Objects;
import java.util.function.Predicate;

Predicate<String> notNull =
        Objects::nonNull;

Predicate<String> nonBlank =
        s -> !s.isBlank();

Predicate<String> valid =
        notNull.and(nonBlank);
```

`Predicate.and` and `Predicate.or` **short-circuit** in order:

- `a.and(b)` calls `b` only if `a` returns true.
- `a.or(b)` calls `b` only if `a` returns false.

Do not swap order if one predicate does not handle null or has side effects. For example, `notNull.and(nonBlank)` handles null input by returning false, whereas `nonBlank.and(notNull)` may throw an exception.

Here both predicates accept `String` and **combine boolean results**, rather than one function producing the input value for the next as in `g ∘ f`.

### 19.2. Consumer: Chaining Two Effects

```java
import java.util.function.Consumer;

Consumer<String> print =
        System.out::println;

Consumer<String> printWithPrefix =
        print.andThen(value ->
                System.out.println("DONE: " + value)
        );

printWithPrefix.accept("BOOK");
// Prints sequentially: BOOK, then DONE: BOOK.
```

The example shows `Consumer.andThen` executes **two effectful actions** in order, without producing a new `String`.

A standalone example needing no helper:

```java
Consumer<String> printTwice =
        ((Consumer<String>) System.out::println)
                .andThen(System.out::println);

printTwice.accept("BOOK");
// Prints two lines of BOOK.
```

**Do not treat `Consumer.andThen` as pure composition** simply because it shares the name `andThen`. Callbacks can log, send notifications, or call services. Sequential execution needs a clear contract when an error in the first action prevents the second from running.

## 20. Design Error: Composing Same Types With Wrong Units

Consider three functions:

```java
Function<Long, Long> discountAmount =
        subtotal -> subtotal / 10L;

Function<Long, Long> shippingFee =
        afterDiscount -> afterDiscount >= 300_000L
                ? 0L
                : 20_000L;

Function<Long, Long> addTax =
        amount -> amount + amount / 10L;
```

They share the type `Long → Long`, so the compiler cannot know which composition makes sense. Yet:

```java
discountAmount.andThen(shippingFee)
```

is **passing the discount amount** into a function expecting the **remaining amount after discount**. It can run, yet violate business rules.

The fix is not abandoning composition; it is making **input/output data semantics** explicit.

For example:

```java
record SubtotalVnd(long amount) {}

record DiscountVnd(long amount) {}

record PayableVnd(long amount) {}
```

and:

```java
Function<SubtotalVnd, DiscountVnd> calculateDiscount;
Function<SubtotalVnd, PayableVnd> applyDiscount;
```

This is a signature sketch. In a real application, check non-negativity, overflow, and the invariant `discount <= subtotal`. With distinct types, an accidental composition is much less likely to pass compilation.

### 20.1. Naming by Value State

Helpful names include:

- `rawText`, `normalizedText`, `validatedSale`.
- `subtotalVnd`, `discountVnd`, `afterDiscountVnd`.
- `lookupOutcome`, `pricedLine`, `receiptRow`.

Readers should see from the name **which step's input it is** and **what checks have already been performed**.

## 21. Side Effects Can Make “Composition” Hard to Reason About

Suppose:

```java
AtomicInteger calls = new AtomicInteger();

Function<Integer, Integer> f = x -> {
    calls.incrementAndGet();
    return x + 1;
};

Function<Integer, Integer> g = x -> x * 2;

Function<Integer, Integer> pipeline =
        f.andThen(g);
```

`pipeline.apply(4)` returns `10` yet also increments `calls`. If we cache the value `10` or replace the call with a constant, the side effect disappears.

This is no longer a pure transformation whose contract is solely taking `Integer` and returning `Integer`. Using `Function` and `andThen` **does not automatically guarantee referential transparency**.

### 21.1. Captured Data May Mutate

```java
final class MutablePolicy {
    int multiplier = 2;
}

MutablePolicy policy = new MutablePolicy();

Function<Integer, Integer> scale =
        x -> x * policy.multiplier;

int first = scale.apply(5); // 10

policy.multiplier = 3;

int second = scale.apply(5); // 15
```

The local variable `policy` may be *effectively final*, yet the object it points to remains mutable. **The same input `5` yields two results** because a hidden dependency changed.

A clearer way is capturing an immutable value:

```java
int fixedMultiplier = policy.multiplier;

Function<Integer, Integer> stableScale =
        x -> Math.multiplyExact(x, fixedMultiplier);
```

Or pass the multiplier as an explicit data parameter into a pure function.

### 21.2. Pure Core and Effect Boundaries

A solid flow typically looks like:

```mermaid
flowchart TD
    A["Shell: read data/I-O"] --> B["Snapshot values"]
    B --> C["f: normalize"]
    C --> D["g: validate"]
    D --> E["h: calculate"]
    E --> F["Immutable result"]
    F --> G["Shell: write/save/send"]
```

Compositions `f`, `g`, `h` are easy to reason about when they take and return **modeled values**, while side effects sit at the orchestrator with explicit error and resource policies.

## 22. Errors and Early Termination in Chains

A standard `Function` chain:

```java
Function<String, Integer> parse =
        Integer::parseInt;

Function<Integer, Integer> reciprocal =
        n -> 100 / n;

Function<String, Integer> pipeline =
        parse.andThen(reciprocal);
```

Produces for inputs:

| Input | Result |
| --- | --- |
| `"5"` | `20` |
| `"4"` | `25` |
| `"abc"` | `NumberFormatException` |
| `"0"` | `ArithmeticException` (division by 0) |

If `parse` throws, `reciprocal` is not called. `andThen` does not “try to keep going” without a value from the preceding step.

### 22.1. From Plain Function to Result When Needed

If errors are business data, an API may need:

```text
parse: String → Result<Integer, ParseError>
compute: Integer → Result<Integer, ComputeError>
```

To compose while preserving errors:

```text
parse(input):
    Failure → keep error, do not call compute
    Success(n) → call compute(n)
```

This is the intuition behind `flatMap`/`bind` in `Result/Either` types in functional programming.

**Important:** `Function.andThen` does not understand `Result`; calling `andThen` directly with a mapper returning Result makes the next step receive **the entire Result**, not the inner success value. To short-circuit with typed errors, use Result's API or an explicit orchestrating function.

### 22.2. Accumulating Errors Differs From Stopping at the First Error

A validation pipeline may need to collect **all errors** of a form, rather than stopping early. This is a different strategy from fail-fast Result and is typically associated with Applicative/Validation composition.

Do not force every validation problem into a single `Function.andThen` if the business needs independent checks run to accumulate errors. **Composition direction and error semantics are two decisions that must both be specified**.

## 23. When to Split Steps, When to Merge?

Suppose:

```java
Function<RawSale, ReceiptRow> pipeline =
        normalizeStep
                .andThen(parseStep)
                .andThen(calculateStep)
                .andThen(renderStep);
```

Merging works well when:

- Each step has a clear name and type.
- Transformation order is stable.
- Each callback is small and independently testable.
- Multiple error branches or effects do not need orchestration.

Merging backfires when:

- There are 12–15 steps named `map1`, `process`, `transform`.
- Steps call I/O adapters without documented error contracts.
- Several steps return Optional/Result/Future requiring distinct flattening mechanisms.
- Specific points need hooks for transactions or metrics.
- Mutable dependencies exist unexpressed in types.

### 23.1. A Short Pipeline Is Not Always Readable

```java
return input.stream()
        .map(this::a)
        .map(this::b)
        .flatMap(this::c)
        .map(this::d)
        .findFirst()
        .orElse(defaultValue());
```

This is a sketch with application-defined methods. Nobody knows:

- Does `a` normalize or write to a database?
- Does `c` drop important data?
- What errors can `d` raise?
- Does `defaultValue()` do I/O and get evaluated eagerly?

Using names like `validatedInput`, `pricedLines`, `eligibleLine`, and `quote` can matter more than choosing `compose` vs. `andThen`.

## 24. Transformations in a Pipeline Can Be Reused

One benefit of composition is that each step can be reused across different chains:

```text
RawSale
  → normalize
  → parse
  → calculate
  → renderReceipt
```

Another workflow may exist:

```text
RawSale
  → normalize
  → parse
  → calculate
  → serializeForApi
```

Both use **the same normalization, parsing, and calculation core**; only the final step differs.

In Java:

```java
Function<RawSale, PricedSale> pricePipeline =
        normalizeStep
                .andThen(parseStep)
                .andThen(calculateStep);

Function<RawSale, ReceiptRow> forReceipt =
        pricePipeline.andThen(renderStep);
```

This is a sketch using types and `...Step` variables from the full program.

If another step needs `PricedSale`, there is no need to copy-paste all normalization and calculation logic. However, a named abstraction should exist for **real business meaning and reuse needs**, not merely to trim line count.

## 25. Reading Method References Does Not Guarantee Knowing Side Effects

In a chain:

```java
var flow = normalize.andThen(repository::save);
```

the signature can compile if `save` takes and returns matching types, yet `repository::save` is still **I/O / data mutation**. Method references do not hide transaction management responsibilities.

A code reviewer needs to classify:

- **Pure transform:** normalization, calculation, invariant checking.
- **Read effect:** reading repository, file, clock, network.
- **Write effect:** saving, sending email, writing audit.
- **Control flow:** early exit, fallback, retry, timeout.

Composing pure transformations is easier to refactor because there is no need to preserve exact invocation counts and timings of hidden I/O inside callbacks.

### 25.1. Do Not “Log to Debug” Inside a Function That Should Be Pure

Instead of:

```java
Function<Sale, PricedSale> calculate = sale -> {
    System.out.println("Pricing " + sale.sku());
    return calculate(sale);
};
```

test `calculate` with concrete data or observe inputs/outputs at the application shell. If full tracing is required, define a contracted mechanism at an appropriate boundary rather than turning every domain mapper into an I/O operation.

## 26. Refactoring From Nested Calls to Composition

An old snippet:

```java
ReceiptRow row =
        render(calculate(parse(normalize(raw))));
```

It expresses the right order, yet with many levels of parentheses, reading inside-out runs counter to data flow.

Refactored with `andThen`:

```java
Function<RawSale, ReceiptRow> pipeline =
        normalizeStep
                .andThen(parseStep)
                .andThen(calculateStep)
                .andThen(renderStep);

ReceiptRow row = pipeline.apply(raw);
```

Or using `compose`:

```java
Function<RawSale, ReceiptRow> pipeline =
        renderStep
                .compose(calculateStep)
                .compose(parseStep)
                .compose(normalizeStep);

ReceiptRow row = pipeline.apply(raw);
```

### 26.1. What Must a Correct Refactor Preserve?

- Order: `normalize → parse → calculate → render`.
- Data fields at every step.
- Validation conditions and `parse` exceptions.
- Overflow detection in `calculate`.
- No new side effects introduced.
- No mutable aliases leaked.
- Display output.

Verification approach: use the same set of valid and invalid `RawSale` inputs, comparing outputs and specified error paths. Do not compare only one happy-path example.

## 27. JUnit 5 Testing: Both Directions Must Yield the Same Result

Place `CompositionDirectionDemo.java` in main sources and the following example in `CompositionDirectionDemoTest.java` in test sources with JUnit Jupiter.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.function.Function;

import org.junit.jupiter.api.Test;

class CompositionDirectionDemoTest {

    private static CompositionDirectionDemo.RawSale valid() {
        return new CompositionDirectionDemo.RawSale(
                " book ",
                " 2 ",
                "100000"
        );
    }

    @Test
    void andThenMeansFirstCurrentThenNext() {
        Function<Integer, Integer> addThree =
                x -> x + 3;

        Function<Integer, Integer> doubleValue =
                x -> x * 2;

        assertEquals(
                14,
                addThree.andThen(doubleValue).apply(4)
        );
    }

    @Test
    void composeMeansBeforeThenCurrent() {
        Function<Integer, Integer> addThree =
                x -> x + 3;

        Function<Integer, Integer> doubleValue =
                x -> x * 2;

        assertEquals(
                11,
                addThree.compose(doubleValue).apply(4)
        );
    }

    @Test
    void bothDirectionsBuildTheSameValuePipeline() {
        var fromAndThen =
                CompositionDirectionDemo.pipelineAndThen();

        var fromCompose =
                CompositionDirectionDemo.pipelineCompose();

        assertEquals(
                fromAndThen.apply(valid()),
                fromCompose.apply(valid())
        );
    }

    @Test
    void realPipelineProducesExpectedReceipt() {
        var output =
                CompositionDirectionDemo.pipelineAndThen()
                        .apply(valid());

        assertEquals("BOOK", output.sku());
        assertEquals(2, output.quantity());
        assertEquals(200_000L, output.amountVnd());
        assertEquals(
                "BOOK x2 = 200000 VND",
                output.text()
        );
    }

    @Test
    void normalizationDoesNotModifyTheRawValue() {
        var raw = valid();

        var normalized =
                CompositionDirectionDemo.normalize(raw);

        assertEquals(" book ", raw.sku());
        assertEquals(" 2 ", raw.quantity());
        assertEquals("BOOK", normalized.sku());
        assertEquals("2", normalized.quantityText());
    }

    @Test
    void rejectsInvalidSku() {
        var input =
                new CompositionDirectionDemo.RawSale(
                        " bad sku ",
                        "2",
                        "100000"
                );

        assertThrows(
                IllegalArgumentException.class,
                () -> CompositionDirectionDemo
                        .pipelineAndThen()
                        .apply(input)
        );
    }

    @Test
    void rejectsNonNumericQuantity() {
        var input =
                new CompositionDirectionDemo.RawSale(
                        "BOOK",
                        "two",
                        "100000"
                );

        assertThrows(
                NumberFormatException.class,
                () -> CompositionDirectionDemo
                        .pipelineAndThen()
                        .apply(input)
        );
    }

    @Test
    void rejectsNonPositiveQuantity() {
        var input =
                new CompositionDirectionDemo.RawSale(
                        "BOOK",
                        "0",
                        "100000"
                );

        assertThrows(
                IllegalArgumentException.class,
                () -> CompositionDirectionDemo
                        .pipelineAndThen()
                        .apply(input)
        );
    }

    @Test
    void detectsArithmeticOverflow() {
        var input =
                new CompositionDirectionDemo.RawSale(
                        "BOOK",
                        "2",
                        Long.toString(Long.MAX_VALUE)
                );

        assertThrows(
                ArithmeticException.class,
                () -> CompositionDirectionDemo
                        .pipelineAndThen()
                        .apply(input)
        );
    }

    @Test
    void purePipelineGivesSameOutputOnRepeat() {
        var pipeline =
                CompositionDirectionDemo.pipelineAndThen();

        var input = valid();

        assertEquals(
                pipeline.apply(input),
                pipeline.apply(input)
        );
    }

    @Test
    void composedMapperWorksInsideOrderedStream() {
        List<CompositionDirectionDemo.RawSale> source =
                List.of(
                        valid(),
                        new CompositionDirectionDemo.RawSale(
                                " pen ", "1", "40000"
                        )
                );

        var outputs = source.stream()
                .map(CompositionDirectionDemo.pipelineAndThen())
                .toList();

        assertEquals(2, outputs.size());
        assertEquals("BOOK", outputs.get(0).sku());
        assertEquals("PEN", outputs.get(1).sku());
        assertEquals(40_000L, outputs.get(1).amountVnd());
    }

    @Test
    void identityDoesNotChangeResult() {
        Function<String, String> strip =
                String::strip;

        Function<String, String> identity =
                Function.identity();

        String input = " PEN ";

        assertEquals(
                strip.apply(input),
                identity.andThen(strip).apply(input)
        );

        assertEquals(
                strip.apply(input),
                strip.andThen(identity).apply(input)
        );
    }

    @Test
    void regroupingPureFunctionsPreservesValue() {
        Function<Integer, Integer> f =
                x -> x + 2;

        Function<Integer, Integer> g =
                x -> x * 3;

        Function<Integer, Integer> h =
                x -> x - 4;

        var left = f.andThen(g).andThen(h);
        var grouped = f.andThen(g.andThen(h));

        assertEquals(left.apply(5), grouped.apply(5));
        assertEquals(17, left.apply(5));
    }
}
```

### 27.1. Why Must Order Tests Use Non-Commutative Functions?

If you choose:

```java
x -> x + 2
x -> x + 3
```

then reversing order still gives `x + 5`. The test can pass even when the developer misunderstood `compose`.

Using **addition then multiplication** produces two distinct answers, giving the test power to catch order reversal.

### 27.2. Why Not Compare Two `Function` Objects With `equals`?

`Function` does not specify `equals` based on transformation contents. Two lambdas with the same behavior are not necessarily equal as objects.

Test by **applying them to defined data**, not by comparing object identity.

### 27.3. Passing Tests Are Not Enough to Prove Purity

A mapper can silently increment a counter and still return the right `ReceiptRow`. Output value tests do not observe the counter. To trust purity, inspect data sources, hidden dependencies, and effects in the implementation.

Composition exercises encourage **pure mappers** because they are easy to regroup and verify, yet the `Function` API itself does not enforce purity.

## 28. Testing Individual Error Steps and Metamorphic Relations

Beyond concrete examples, we can state:

### 28.1. Idempotent Normalization

For non-null strings under the example's normalization:

\[
normalizeSku(normalizeSku(x))=normalizeSku(x)
\]

Example `normalizeSku` taking and returning String:

```java
Function<String, String> normalizeSku =
        s -> s.strip().toUpperCase(java.util.Locale.ROOT);

String once = normalizeSku.apply(" book ");
String twice = normalizeSku.apply(once);

assertEquals(once, twice);
```

This is a **property to test** within the chosen domain. If another normalization step introduces time or mutable state, the property may no longer hold.

### 28.2. Composition Across Two Representations

For every valid `RawSale` where arithmetic does not overflow:

```text
pipelineAndThen(raw).equals(pipelineCompose(raw))
```

We can generate many valid inputs to compare, not just one `BOOK` code.

For invalid data, contracts for **error types** and **error detection order** must be specified. Do not claim two pipelines are “completely equal” simply because a few successful inputs return matching results.

### 28.3. Quantity Scaling Relation

For a fixed non-negative unit price without overflow:

```text
amount(price, quantity * 2) =
    amount(price, quantity) * 2
```

This relation applies to **line amount** in the example. If total payable includes threshold discounts or per-order shipping fees, do not transfer this property to **total payable** without proof.

## 29. Debugging: Tracing by Type, Value, and Error

An investigation workflow when results are wrong:

1. Record the source `RawSale` or anonymized sample data.
2. Check `normalize`: were SKU and numeric strings normalized as expected?
3. Check `parse`: do quantity and price have the right units and valid domain?
4. Check `calculate`: did multiplication overflow or violate currency policy?
5. Check `render`: did it swap units or concatenate the wrong fields?
6. Check the shell: did it pick the wrong pipeline, use stale results, or misformat the response?

### 29.1. Breakpoints per Function

To debug, you do not have to inject:

```java
.map(x -> {
    System.out.println(x);
    return x;
})
```

into the pure core. Place breakpoints in `normalize`, `parse`, `calculate`, or unit-test each function individually. If production logging is needed, place diagnostics at boundaries according to data-protection policies.

### 29.2. Splitting a Chain for Observation

```java
NormalizedSale n = normalize(raw);
Sale s = parse(n);
PricedSale p = calculate(s);
ReceiptRow r = render(p);
```

When investigating failures, this form is often clearer than a single line `render(calculate(parse(normalize(raw))))`. Once the contract is clear, a named pipeline can be kept for reuse.

## 30. Performance: Do Not Guess From Syntax

`Function.andThen` and `Function.compose` create objects representing composed function calls. The JIT can optimize many cases; yet actual cost depends on:

- Whether call sites are inlined.
- What data callbacks capture.
- Whether boxing/unboxing occurs from `Function<Integer,Integer>`.
- Whether intermediate records are allocated.
- Whether number parsing or regex validation runs repeatedly.
- Whether I/O occurs inside mappers.
- Whether a pipeline is reused or rebuilt per element.
- Source data characteristics and collection size.

### 30.1. Reusing a Pipeline When Appropriate

If the same chain applies to many inputs:

```java
Function<RawSale, ReceiptRow> pipeline =
        CompositionDirectionDemo.pipelineAndThen();

List<ReceiptRow> rows = source.stream()
        .map(pipeline)
        .toList();
```

This clearly expresses building a pipeline once and applying it to many values. However, do not hold a singleton pipeline if it captures **per-request mutable state** or short-lived resources.

### 30.2. Purity Does Not Guarantee a Cheap Algorithm

A pure function can have very high complexity. Chaining multiple pure transformations can increase allocations or repeat computations.

If performance matters, measure with representative workloads, analyze allocation/profiling, and optimize **after** tests guard semantics. Do not change currency types or strip validation just to make a pipeline look shorter.

## 31. When Should `compose`/`andThen` Not Be Used?

There are cases where `if`, `switch`, or intermediate variables are better.

### 31.1. Many Business Branches

If:

```text
If customer does not exist → stop
If SKU is out of stock → return error
If catalog fails → retry
If eligible → compute quote
If payment succeeds → send notification
```

then a linear `Function.andThen` chain may not adequately express branching and error/effect boundaries. Use a **domain result type**, shell orchestration, or an explicit workflow model.

### 31.2. Needing to Observe Multiple Intermediate Values

When you need to retain subtotal, discount, and after-discount to build a `Quote`, using an intermediate result record or named local variables is usually clearer than forcing `Function<Long,Long>` compositions.

### 31.3. Closed Set of Variants

If a domain has only three fixed legal states, a `sealed interface` and exhaustive branching can be easier to verify than a registry containing arbitrary callbacks.

### 31.4. Composition Direction Confuses Readers

A development team may adopt a convention **preferring `andThen` when reading Java data flows left to right**. `compose` remains useful when expressing outer functions or matching mathematical notation, yet avoid mixing both styles arbitrarily in the same pipeline if it makes identifying the first step difficult.

## 32. Composition Direction Review Checklist

Before accepting a chain of transformations, verify:

- [ ] I know the **input/output types** of each step.
- [ ] I know the **order in which values flow** through the steps.
- [ ] `f.andThen(g)` is read as **f first, g second**.
- [ ] `f.compose(g)` is read as **g first, f second**.
- [ ] I do not confuse **written notation order** with **execution order**.
- [ ] Each transformation has a name matching business meaning.
- [ ] Signatures do not use the same primitive type to mask different units.
- [ ] Callbacks in the pure core do not read/write hidden state.
- [ ] Composition does not silently swallow errors or drop missing data.
- [ ] If using `Optional`, I understand when `map` skips the callback.
- [ ] If using `flatMap`, I understand which states are flattened and whether information is lost.
- [ ] If using Stream, I understand lazy intermediate operations and terminal operations.
- [ ] If using Future, I understand errors, executors, timeouts, and cancellation.
- [ ] There are tests using non-commutative functions to detect order reversal.
- [ ] There are tests for boundary inputs, parse failures, overflow, and input immutability.
- [ ] If the pipeline gets too long, I can split it into named steps for debugging.
- [ ] Converting `compose` to `andThen` preserves the **exact order**, not just compilation.
- [ ] Performance is measured with real data, not inferred from lambda count.

A checklist is a thinking tool, not a rigid rule. The goal is **readability of value-flow meaning**, not achieving a minimum method count.

## 33. Common Misconceptions

**“`f.compose(g)` runs f first.”** False. `g` runs first, then `f`.

**“`f.andThen(g)` runs g first because g is inside parentheses.”** False. `f` runs first.

**“`g ∘ f` means g before f.”** False. Apply `f` then `g`.

**“Associativity allows reversing function order.”** False. It only allows changing grouping while preserving order.

**“Functions with the same types can be composed in any order.”** False. Units and business meanings may differ.

**“A pipeline that compiles has correct business logic.”** False. The compiler checks types, not pricing policies or error preservation.

**“Creating a Function with compose processes data immediately.”** False. You must call `apply` or let another API invoke the callback.

**“Function composition caches results automatically.”** False. There is no default memoization.

**“`andThen` runs steps in parallel automatically.”** False. It is sequential data-dependent composition.

**“A `Function` is always pure because it is a functional interface.”** False. Callbacks can perform I/O or capture mutable state.

**“With Stream, all of the first map finishes before the second map starts.”** Not guaranteed; pipelines can process element-by-element.

**“`Stream.map` always invokes the mapper once per element.”** Not an absolute contract when optimizations, short-circuiting, or certain terminals apply.

**“`Optional.map` and `Stream.map` have the same execution timing.”** False. `Optional.map` runs when called if present; `Stream.map` is lazy intermediate.

**“`optional.map(f).map(g)` always equals `optional.map(f.andThen(g))`.”** Not if `f` can return null and `Optional.map` converts null to empty.

**“`flatMap` is just another syntax for `compose`.”** False. It composes functions returning results already inside a context and flattens the corresponding wrapper level.

**“`thenCompose` automatically handles timeouts and task cancellation.”** False. It does not replace task lifecycle management.

**“`Function.identity` creates a copy of data.”** False. It returns the input value itself per identity semantics.

**“Renaming variables to f, g, h makes code more functional.”** No. In real code, clear domain names are usually more helpful than short symbols.

**“Using lots of `compose` is always more readable than step-by-step calls.”** No. A long unnamed chain can make debugging harder.

**“Pure functions never have exceptions.”** Not necessarily. A function may define an error on an invalid input domain; a clear error contract is still required.

**“Seeing no logs in callbacks proves purity.”** No. They can still read the clock, randomness, caches, or mutable dependencies.

**“Refactoring into one line is a success.”** Not if it alters order, loses errors, or hides side effects.

## 34. Practice Exercises

### Exercise 1 — Reading Basic Compose Direction

Given:

```java
Function<Integer,Integer> plusFive = x -> x + 5;
Function<Integer,Integer> timesThree = x -> x * 3;
```

Calculate `plusFive.andThen(timesThree).apply(2)` and `plusFive.compose(timesThree).apply(2)`. Write each step instead of guessing the answer.

### Exercise 2 — Mathematical Notation

Given `f:A→B`, `g:B→C`, `h:C→D`. Write `h ∘ g ∘ f` using:

1. `andThen`.
2. `compose`.
3. Nested `apply` calls.

Point out which step runs first in all three expressions.

### Exercise 3 — Spotting an Order-Reversal Bug

A developer writes:

```java
Function<Integer,Integer> pipeline =
        doubleValue.compose(addThree);
```

but the specification requires “double first then add three”. Is the code right? Evaluate input `4` and rewrite using both `compose`/`andThen` if needed.

### Exercise 4 — Type Checking

Given:

```java
Function<String,Integer> length = String::length;
Function<Integer,String> label = n -> "Length=" + n;
Function<Long,Boolean> positive = n -> n > 0L;
```

Which pairs can be directly connected with `andThen`? To connect `length` with `positive`, what kind of type conversion is needed? Do not use unsafe casts.

### Exercise 5 — Value Tracing

With `" book "` and functions `strip`, `uppercase`, `length`, record the value/type after each step. Why does swapping uppercase and strip generally not change length in this example, yet we cannot treat **every pair of functions as commutative**?

### Exercise 6 — Nested Calls

Convert:

```java
render(calculate(parse(normalize(raw))))
```

into two Java expressions:

1. `normalizeStep.andThen(...)`.
2. `renderStep.compose(...)`.

Use the type diagram of `CompositionDirectionDemo` to verify.

### Exercise 7 — Writing a Reusable Pipeline

Build `Function<RawSale,PricedSale>` stopping at the pricing step. Then append `renderStep` with `andThen` to build the receipt-printing pipeline. Why does this avoid copy-pasting parsing logic?

### Exercise 8 — Immutable Input

Create `RawSale`, call `normalize`, and verify the old record still retains whitespace while the new record has an uppercase SKU. If `RawSale` held a `StringBuilder` instead of `String`, what ownership issue would need attention?

### Exercise 9 — Test Detecting Order Reversal

Write a JUnit test using `x -> x + 3` and `x -> x * 2` to detect when `compose` is mistakenly used as `andThen`. Why would using two additions make the test weak?

### Exercise 10 — Identity Law

Use `Function.identity()` to verify that results of `identity.andThen(strip)` and `strip.andThen(identity)` equal `strip` on a set of valid strings. Should `Function` objects be compared with `equals`? Why?

### Exercise 11 — Associativity Law

Create three pure integer functions, comparing `f.andThen(g).andThen(h)` against `f.andThen(g.andThen(h))` across multiple non-overflowing inputs. Explain why this is not permutation.

### Exercise 12 — Parse Failures

Create three `RawSale` inputs:

1. Valid SKU with spaces.
2. Quantity `"two"`.
3. Large price and quantity 2 causing overflow.

Predict which step throws which exception type. Write tests ensuring the pipeline does not return a fake successful `ReceiptRow`.

### Exercise 13 — Replacing Exceptions With a Named Result

Design `Result<ReceiptRow,ProcessingError>` or a sealed domain result with errors:

- `INVALID_QUANTITY`.
- `INVALID_SKU`.
- `AMOUNT_OVERFLOW`.

Describe how to compose fail-fast without using `Function.andThen` as if it automatically unwrapped `Result`. Do not assume JDK 17 includes a built-in generic Result.

### Exercise 14 — Optional `map`/`flatMap`

Function `lookupName(id)` returns `Optional<String>`. Determine the types of:

```java
Optional.of("C01").map(this::lookupName)
Optional.of("C01").flatMap(this::lookupName)
```

State a case where flattening should not be done because two layers of absence have different meanings.

### Exercise 15 — Null in Optional

Write a `Function<String,String> f` that returns null and a `g` that does not accept null. Compare:

```java
Optional.of("x").map(f).map(g)
Optional.of("x").map(f.andThen(g))
```

Why can't you refactor mechanically even though the output types look the same?

### Exercise 16 — Reading a Stream Pipeline

A stream has `.map(f).map(g).limit(2).toList()`. Can you conclude all source elements were processed through `f`? Why must you not put email sending inside `f` and rely on the terminal operation to ensure every email was sent?

### Exercise 17 — Future and `thenCompose`

Suppose `fetchAsync(id)` returns `CompletableFuture<Customer>`. Compare:

```java
future.thenApply(id -> fetchAsync(id))
future.thenCompose(id -> fetchAsync(id))
```

Identify both result types. Present one exception/timeout risk that `thenCompose` does not automatically solve.

### Exercise 18 — Predicate and Order

Create `notNull` and `nonBlank`. Compare `notNull.and(nonBlank)` and `nonBlank.and(notNull)` with null input. Why can't `and` here be understood like a plain `Function.andThen`?

### Exercise 19 — Consumer With Side Effects

Use `Consumer.andThen` to print two log lines. If the first consumer throws an exception, does the second run? If logging is business-critical, what additional decisions about retries and transactions are needed at the boundary orchestrator?

### Exercise 20 — Wrong Meaning Despite Matching Types

Given `discountAmount` and `shippingFee` both of type `Function<Long,Long>`. Write a pipeline that compiles yet is wrong because it passes discount amount where amount after discount is expected. Propose unit-specific records to prevent this mistake.

### Exercise 21 — Debugging a Long Pipeline

A method uses eight consecutive `map` calls, each callback vaguely named. Propose how to split into business-named functions, a type table at each boundary, and a test suite illustrating before/after values.

### Exercise 22 — Mutable Closure

A lambda multiplies an amount by `policy.multiplier` in a mutable object. Create a case where the same input yields two results when multiplier changes. Rewrite using immutable config or an explicit parameter.

### Exercise 23 — Property-Based Test

Create a set of valid `RawSale` values with non-overflowing SKU, quantity, and non-negative price. Compare `pipelineAndThen` and `pipelineCompose` across all elements. Record the counterexample input if the two pipelines disagree.

### Exercise 24 — Performance Cost

A program builds a new `pipelineAndThen()` inside a one-million-row loop. Propose moving pipeline construction outside the loop, then plan a benchmark to measure whether this is significant. Why are result tests still necessary?

### Exercise 25 — When Not to Compose Linearly?

A workflow must branch if the customer does not exist, retry on database timeout, calculate charges, and send email after commit. Propose a **pure core / imperative shell** architecture and appropriate error types. Why shouldn't every step be turned into a plain `Function.andThen`?

### Self-Check Question

**If you see `h.compose(g).compose(f)`, where do you start reading execution order and why?**

**From `f`, then `g`, and finally `h`.** `compose` means the passed-in function executes before the receiver; thus the chain `h.compose(g).compose(f)` corresponds to `h(g(f(x)))`, i.e., the data path `x → f → g → h`. The same order can be expressed as `f.andThen(g).andThen(h)`. The two forms differ in **syntactic reading direction**, not in the **intended value path**.

## 35. Summary

Function composition lets us build **one large transformation from many small transformations**, yet understanding a chain depends on three factors:

1. **Composition direction.** In Java, `f.andThen(g)` runs **f then g**; `f.compose(g)` runs **g then f**. Mathematical notation `g ∘ f` also executes **f before g**.
2. **Types and semantics at every boundary.** A path `A → B → C` must match types, yet must also preserve units, invariants, and business meaning. The compiler does not automatically notice when you pass a “discount amount” into a function expecting “post-discount amount”.
3. **Execution context and effects.** Creating a `Function` does not process data yet; `Stream.map` can be lazy; `Optional.map` has presence/absence and null rules; `thenCompose` composes asynchronous steps. No operator automatically turns an I/O callback into a pure function.

Prefer **small named functions with clear inputs/outputs and no hidden effects**; use `andThen` when you want to read forward along data flow and `compose` when expressing outer-wrapping functions in mathematical style. When multiple error branches, async tasks, or side effects are involved, use appropriate models and boundaries rather than stretching a meaningless chain. A good pipeline is one that others **can read accurately from input to result, diagnose failures at the right step, and verify with tests**.
