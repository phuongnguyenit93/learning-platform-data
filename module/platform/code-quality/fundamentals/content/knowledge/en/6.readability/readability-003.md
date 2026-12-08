# Consistent Vocabulary Across Code, Data, and Domain

A developer reads the variable `total` in a billing service and assumes it is the **merchandise subtotal**. The API author treats `total` as the **amount the customer must pay**. In the database, the `order_total` column stores the **post-discount amount**, while the UI displays the label “Total”. Each of those four usages looks reasonable in isolation, yet when combined they can cause a maintainer to miscalculate fees, write inaccurate reports, or apply a promotion policy to the wrong amount.

In the **Readability** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, naming quality does not stop at reading a single line of code. The goal is for readers to recognize **the same business concept** as it flows across documentation, Java, APIs, databases, error messages, and UI; and at the same time recognize **two different concepts** even when they look similar on the surface. That contributes to making source code reliable, easy to understand, and easy to change.

## 1. Consistency of Meaning, Not Just Spelling

**Domain vocabulary** is the set of concepts used to describe how a system operates: orders, payments, discounts, amount due, refunds, deliveries, and so on.

A good term should answer two questions:

1. **What does it represent?** Is there a definition clear enough to distinguish it from nearby concepts?
2. **Where does it appear?** As it crosses different technical layers, does the naming preserve the exact same meaning?

Consistency does **not** mean every layer must use the exact same character string. Business documentation and the UI may write in Vietnamese “Số tiền phải thanh toán” (Amount due), Java uses `amountDueVnd`, JSON uses `amountDueVnd`, and SQL uses `amount_due_vnd`. They map to **one concept** and follow each layer's naming conventions.

Conversely, two fields both named `total` do not necessarily mean the same thing. One field might be total merchandise price before discounts; the other might be the remaining balance owed after partial payment. **Same word does not imply same domain meaning.**

| Level | Question | Desired outcome |
| --- | --- | --- |
| **Semantics** | Do the names refer to the same thing and the same calculation rule? | One shared definition per concept |
| **Distinction** | Do two concepts differ in timing, scope, or unit? | Names precise enough to prevent misuse |
| **Syntax** | Do names follow Java, JSON, SQL, and UI conventions? | Readers can predict corresponding names across layers |
| **Traceability** | Can we tell which rule produced this data field? | Easy to trace from requirements to code and data, and back |

## 2. Running Example: An Order with Discount and Partial Payment

Suppose the business requirement is:

> “A customer receives a discount amount off the merchandise price. After subtracting the discount, the customer may pay partially and later pay the remaining balance.”

The phrase **“total amount”** alone is no longer enough to represent every monetary amount in this flow. We need to define:

| Business term | Java/JSON name | Exact meaning | Example value |
| --- | --- | --- | --- |
| **Merchandise subtotal** | `merchandiseSubtotalVnd` | Total price of items before applying discount, excluding shipping and tax in this example | 500,000 |
| **Discount amount** | `discountAmountVnd` | Discount applied to the merchandise price | 50,000 |
| **Amount due** | `amountDueVnd` | Payment obligation of the order in this example scope, after discount | 450,000 |
| **Paid amount** | `paidAmountVnd` | Amount the customer has already paid and recorded | 200,000 |
| **Outstanding amount** | `outstandingAmountVnd` | Unpaid portion of the current payment obligation | 250,000 |

Relationships in the **illustrative model**:

```text
amountDueVnd = merchandiseSubtotalVnd - discountAmountVnd
outstandingAmountVnd = amountDueVnd - paidAmountVnd
```

Assume `0 <= discountAmountVnd <= merchandiseSubtotalVnd` and `0 <= paidAmountVnd <= amountDueVnd`. These formulas apply only to this example **without taxes, fees, refunds, overpayments, or post-payment order modifications**. If the product includes those cases, additional concepts and rules must be defined rather than silently stretching the meaning of existing names.

**Key distinction:** `amountDueVnd` and `outstandingAmountVnd` might both be referred to in conversation as “what the customer has to pay”, yet one is the **order's total obligation** and the other is the **currently unpaid portion**. Once the customer pays 200,000 VND, these two figures differ; sharing the name `total` or `remaining` easily hides that difference.

## 3. Consequences When Each Layer Uses a Different Meaning

Suppose a system currently uses these names:

| Where it appears | Current name | How readers may interpret it | What data is actually stored |
| --- | --- | --- | --- |
| Business doc | “Total amount” | Total value of the order | Unspecified |
| Java | `total` | Merchandise subtotal | Merchandise price after discount |
| JSON API | `balance` | Account balance or amount still owed | Merchandise price after discount |
| SQL | `order_total` | Total money for the whole order | Merchandise price after discount |
| UI | “Remaining to pay” | Unpaid amount | Merchandise price after discount, without subtracting paid amount |

For the order in our example, a report selecting `balance` and printing “accounts receivable 450,000 VND” will **disagree with the actual remaining debt of 250,000 VND**. The bug originates from misunderstanding the data, even though the SQL query is completely valid syntactically.

### 3.1. Ambiguous Names Increase Cognitive Load

When encountering `total`, `value`, `data`, `result`, `flag`, or `status`, readers have to search the declaration, data flow, and calculation logic to figure out what it means. When names carry meaning and units, reading and reviewing are much more direct:

```java
// Hard to determine meaning:
long total = subtotal - discount;
long remaining = total - paid;

// Easy to map to the domain glossary:
long amountDueVnd = merchandiseSubtotalVnd - discountAmountVnd;
long outstandingAmountVnd = amountDueVnd - paidAmountVnd;
```

Simply renaming **does not prove** the system is correct. Data and formulas must be cross-checked to confirm the new names match actual current semantics; otherwise, nicer names can make people trust a false assumption.

### 3.2. Synonyms Can Hide Duplicate Rules

`netTotal`, `finalPrice`, `payable`, and `billAmount` might all refer to the same concept, or each might represent a different calculation step. Without clear definitions, a team easily writes multiple similar functions that apply discounts differently:

```java
long calculateFinalTotal(...);
long computePayable(...);
long getNetAmount(...);
```

Do not rush to merge three functions just because they sound alike. First inspect inputs, outputs, timing of calculation, and which charges are included. **Standardize to a single name only** when they truly represent the same concept.

### 3.3. One Word with Multiple Meanings Causes State Conflicts

`completed` for an order might mean delivered; `completed` for a payment might mean funds were captured. If both use a flag `isDone`, readers can barely tell which status is being checked. Two state domains should be named separately, such as `paymentStatus` and `fulfillmentStatus`, with well-defined values.

For example, `SHIPPED` (handed off to carrier) differs from `DELIVERED` (delivered to recipient); `PAID` differs from `REFUNDED`. Names should describe the **business event or condition**, not rely on two values sitting next to each other in a workflow.

## 4. Building a Shared Domain Glossary

A **glossary** is a simple tool to reduce debate and guesswork when multiple teams collaborate. The glossary should be discussed with domain experts, not invented by developers alone.

Each entry should include at minimum:

| Component | Question to answer | Illustration for `amountDueVnd` |
| --- | --- | --- |
| Canonical name | What is this concept called? | Amount due |
| Definition | What does the value represent? | Payment obligation of the order after discount within the agreed scope |
| Formula/rule | Calculated from what data? | Merchandise subtotal minus discount amount |
| Unit and type | VND, cents, integer, or decimal? | VND, stored as `long` integer |
| Timing and scope | Fixed or changes on payment? | Belongs to the order; does not decrease on partial payment |
| Exclusions | Easily confused with what? | Not the unpaid balance; excludes fees/taxes in this example |
| Layer mappings | Names in Java, API, SQL, UI? | `amountDueVnd` / `amount_due_vnd` / “Amount due” |
| Owner | Who can finalize or change meaning? | Payment domain owner per product process |

A helpful glossary includes **distinguishing examples**. For instance: “When 200,000 out of 450,000 VND has been paid, `amountDueVnd` remains 450,000, while `outstandingAmountVnd` is 250,000.” Such examples prevent misinterpretation far better than generic definitions.

There is no need to catalog every local variable; focus on important, easily confused terms that cross multiple layers or carry high change risk. A loop counter `i` in a small scope normally does not belong in the glossary.

### 4.1. Consistent Naming Conventions Across Layers

| Context | Illustrative convention | Notes |
| --- | --- | --- |
| Vietnamese docs & UI | “Số tiền còn phải thanh toán” | Use language users understand while keeping exact meaning |
| Java | `outstandingAmountVnd` | `lowerCamelCase`, noun reflecting value, plus unit when helpful |
| Java method | `calculateAmountDueVnd(...)` | Verb expresses calculation; avoid `get...` if significant business calculation is performed that readers should notice |
| JSON API | `outstandingAmountVnd` | Follow API conventions; do not rename arbitrarily as it affects clients |
| SQL | `outstanding_amount_vnd` | `snake_case` per schema convention |
| Boolean variable | `isPaymentCompleted` or `hasOutstandingBalance` | Name can answer a true/false question |
| Enum | `PaymentStatus.PAID`, `FulfillmentStatus.DELIVERED` | Type name clarifies the value domain |

Using `Vnd` in every monetary name is not mandatory; if the entire system uses a `Money` type carrying currency, or a consistent convention embeds units in the data type, repetition can be avoided. However, for bare integer fields crossing APIs or databases, unit suffixes help avoid confusing VND with other currencies.

### 4.2. Avoid Abbreviations and Literal Word-for-Word Translation

Names like `amt`, `disc`, `bal`, and `qty` may be familiar inside one team yet obscure to newcomers or people from another domain. Only use abbreviations that are common and agreed upon in the project. Conversely, do not make names overly long just to list every condition, such as `amountDueAfterDiscountBeforeShippingAndTaxForNormalOrdersVnd`. A good name should be clear **in the right context**; detailed definitions belong in the domain contract and data types.

When translating between Vietnamese and English, prioritize **the concept**: “công nợ còn phải thu” may map to `outstandingReceivable` in an accounting context, whereas “số tiền còn phải thanh toán” at checkout is `outstandingAmount`. Pick domain-appropriate terms rather than translating word by word.

## 5. Java Example: Naming According to Confirmed Semantics

Let us implement the calculation from the simple order model in section 2. Agreed rules:

1. Merchandise subtotal and discount are non-negative integer VND amounts.
2. Discount does not exceed merchandise subtotal.
3. Amount due equals merchandise subtotal minus discount.
4. Paid amount is non-negative and does not exceed amount due.
5. Outstanding amount equals amount due minus paid amount.

### 5.1. Hard-to-Read Example Due to Ambiguous Terms

```java
static long getRemaining(long total, long off, long paid) {
    long finalTotal = total - off;
    return finalTotal - paid;
}
```

This method may return the right result for matching data, yet `total`, `off`, and `finalTotal` fail to clarify which amounts are included, whether pre- or post-discount, or what unit is used. Callers might pass the post-discount amount into `total` and cause the discount to be subtracted twice.

### 5.2. Version Expressing the Contract Through Names

```java
package com.example.orders;

public final class OrderAmounts {
    private OrderAmounts() {
        // Utility class; do not instantiate.
    }

    public static long calculateAmountDueVnd(
            long merchandiseSubtotalVnd,
            long discountAmountVnd) {

        if (merchandiseSubtotalVnd < 0
                || discountAmountVnd < 0
                || discountAmountVnd > merchandiseSubtotalVnd) {
            throw new IllegalArgumentException("Invalid merchandise subtotal or discount");
        }
        return merchandiseSubtotalVnd - discountAmountVnd;
    }

    public static long calculateOutstandingAmountVnd(
            long amountDueVnd,
            long paidAmountVnd) {

        if (amountDueVnd < 0
                || paidAmountVnd < 0
                || paidAmountVnd > amountDueVnd) {
            throw new IllegalArgumentException("Invalid amount due or paid amount");
        }
        return amountDueVnd - paidAmountVnd;
    }
}
```

Parameter names identify the **role** of each monetary value right at the call site. Two methods separate the payment obligation from the remaining balance; readers do not need to know the formula beforehand to grasp the difference. Input validation ensures the names reflect valid data domains rather than having pretty names while accepting nonsensical inputs.

`long` subtraction in both methods is safe given the validated input bounds: we always subtract a value between 0 and a non-negative minuend, so the result is non-negative and cannot overflow `Long.MAX_VALUE`. In a real system with fees, taxes, refunds, or multiple currencies, contracts and component names must be extended accordingly.

### 5.3. Call Sites Expose Semantic Mismatches

```java
long merchandiseSubtotalVnd = 500_000L;
long discountAmountVnd = 50_000L;
long paidAmountVnd = 200_000L;

long amountDueVnd = OrderAmounts.calculateAmountDueVnd(
        merchandiseSubtotalVnd, discountAmountVnd);
long outstandingAmountVnd = OrderAmounts.calculateOutstandingAmountVnd(
        amountDueVnd, paidAmountVnd);

// amountDueVnd = 450_000
// outstandingAmountVnd = 250_000
```

When modifying debt collection logic, `outstandingAmountVnd` makes clear it is the value to use; if `amountDueVnd` were substituted by mistake, the discrepancy would stand out in code review.

### 5.4. Tests Named After Business Behavior

```java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class OrderAmountsTest {
    @Test
    void discountReducesAmountDue() {
        assertEquals(450_000L,
                OrderAmounts.calculateAmountDueVnd(500_000L, 50_000L));
    }

    @Test
    void partialPaymentReducesOutstandingAmountNotAmountDue() {
        long amountDueVnd = OrderAmounts.calculateAmountDueVnd(
                500_000L, 50_000L);

        assertEquals(450_000L, amountDueVnd);
        assertEquals(250_000L,
                OrderAmounts.calculateOutstandingAmountVnd(
                        amountDueVnd, 200_000L));
    }

    @Test
    void fullyPaidOrderHasNoOutstandingAmount() {
        assertEquals(0L,
                OrderAmounts.calculateOutstandingAmountVnd(
                        450_000L, 450_000L));
    }

    @Test
    void invalidDiscountIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> OrderAmounts.calculateAmountDueVnd(
                        100_000L, 120_000L));
    }

    @Test
    void overpaymentIsNotSupportedByThisModel() {
        assertThrows(IllegalArgumentException.class,
                () -> OrderAmounts.calculateOutstandingAmountVnd(
                        100_000L, 120_000L));
    }
}
```

Test names express the **rules to preserve**. If the system later supports overpayments or refunds, these test names make clear that doing so is a business-model change, not just a variable rename.

These are illustrative examples for learning naming and contract enforcement; they do not represent a test execution report from a project.

## 6. Preserving Meaning Across Java, APIs, Databases, and UI

A sales API might return the following JSON fields:

```json
{
  "merchandiseSubtotalVnd": 500000,
  "discountAmountVnd": 50000,
  "amountDueVnd": 450000,
  "paidAmountVnd": 200000,
  "outstandingAmountVnd": 250000
}
```

In the database, the same semantics can live in columns `merchandise_subtotal_vnd`, `discount_amount_vnd`, `amount_due_vnd`, `paid_amount_vnd`, and `outstanding_amount_vnd`. The UI displays “Merchandise subtotal”, “Discount”, “Amount due”, “Paid”, and “Remaining to pay”.

```mermaid
flowchart LR
    A["Domain: Outstanding amount"] --> B["Java: outstandingAmountVnd"]
    B --> C["JSON: outstandingAmountVnd"]
    B --> D["SQL: outstanding_amount_vnd"]
    C --> E["UI: Remaining to pay"]
    D --> F["Reports: Unpaid balance"]
```

This diagram does not mean each layer should recompute the same formula. For derived values, the team must establish the **source of truth**, where computation occurs, and the synchronization mechanism; if the same number is persisted in multiple places, consistency must be guaranteed. Consistent vocabulary helps detect semantic drift, but does not replace data synchronization design.

### 6.1. Distinguish Presentation Differences from Semantic Differences

| Observation | How to handle |
| --- | --- |
| Java uses `camelCase`, SQL uses `snake_case` | Purely syntactic convention difference; map directly |
| UI in Vietnamese, API in English | Use Vietnamese labels matching the definition, no word-for-word translation needed |
| API stores VND, UI renders “450.000 đ” | Display formatting does not change the monetary amount |
| API returns `amountDueVnd`, UI labels it “Remaining to pay” | Likely **semantically wrong** after partial payment; use `outstandingAmountVnd` |
| Field `balance` in wallet service vs. debt service | May represent two different domains; use distinct names or contexts |

Names and formulas should be **traceable** via a mapping table, API contract, or schema documentation, especially when data is shared across teams. If two names coexist for compatibility reasons, clearly document which is canonical and which is a legacy alias.

### 6.2. Do Not Sacrifice Data Compatibility Just to Rename

Renaming a local variable is usually straightforward. Renaming a JSON field, SQL column, or inter-service event can **break active clients** even when semantics stay unchanged.

For example, if an old API has `total` and the team decides to standardize on `amountDueVnd`, a controlled transition looks like this:

1. **Verify the true meaning of `total`** in stored data and all call sites; do not assume the old name was accurate.
2. **Finalize the canonical name**, definition, and effective scope; update API docs and glossary.
3. **Support transition mapping** at the compatibility boundary—for example, an internal adapter mapping `total` to `amountDueVnd` if the two fields are truly equivalent.
4. **Migrate clients incrementally**, updating queries, reports, schema contracts, and tests; monitor traffic still using the old name.
5. **Retire the legacy alias** according to the versioning policy and published deprecation notice.

Do not maintain `total` and `amountDueVnd` as two independent sources of truth; they can diverge. If an API returns both fields during transition, define a single computation source and ensure both values match. Never rename public columns or attributes directly without checking dependents.

## 7. When to Use One Term vs. When to Separate Terms

The principle “one concept, one canonical name” has limits: systems can contain multiple **bounded contexts** with differing interpretations.

For example:

- For logistics, “order completed” may mean **delivered to the recipient**.
- For accounting, “order completed” may mean **payment collected in full and documents finalized**.
- For customer support, “order completed” may mean **all support tickets closed**.

If those three definitions differ, forcing all of them into a single boolean `completed` loses information. Define concepts like `deliveredAt`, `paymentSettledAt`, or `supportCaseClosedAt`, depending on the actual event being tracked.

To decide whether two names can be unified, ask:

1. Do both values measure the same **entity** and **point in time**?
2. Do they share the same **unit**, **formula**, **conditional rules**, and **error paths**?
3. If one value changes, must the other change in the exact same way?
4. Do they share the same **lifecycle** and business owner?

If important differences exist, keep two names; if they mean the same thing, pick one canonical name and map syntactic variants. “Consistency” does not mean erasing real business distinctions.

## 8. Process for Improving Vocabulary in Existing Code

When facing a codebase that has evolved over many years, avoid renaming wholesale based on gut feeling. Use a small improvement cycle:

```mermaid
flowchart TD
    A["Pick a business flow or confusion-prone bug"] --> B["List names across docs, Java, API, SQL, UI"]
    B --> C["Cross-check real data and formulas"]
    C --> D{"Do different names mean the same thing?"}
    D -- "Yes" --> E["Choose canonical term and mapping table"]
    D -- "No or unclear" --> F["Ask domain owner, separate concepts"]
    E --> G["Refactor in small scope while preserving compatibility"]
    F --> G
    G --> H["Test behavior, schema, and data"]
    H --> I["Review, update glossary, and monitor"]
```

### Step 1 — Gather Names and Real Data Examples

Start with an important flow, such as “calculating outstanding amount”. Record names from documentation, user-facing wording, Java methods, JSON fields, SQL columns, report structures, and test names. At the same time, collect **a few valid data cases** that distinguish interpretations—such as an unpaid order and a partially paid order.

### Step 2 — Confirm Meanings and Boundaries

Place each name next to its definition and formula. If `finalTotal` means “after discount” in one place and “still owed” in another, split them into `amountDueVnd` and `outstandingAmountVnd`. If a name cannot be verified from documentation, consult the domain owner before standardizing.

### Step 3 — Rename by Risk Level

Prioritize low-impact changes: local variable names, parameter names, module-internal methods, tests, and docs. For APIs, SQL schemas, events, and reports, evaluate compatibility and use adapters or versioned migrations. Avoid mixing **semantic changes** and **renames** in the same hard-to-verify change.

### Step 4 — Verify Behavior and Understandability

Test values before/after discounts and before/after payments; ensure API contracts, queries, and reports still use the right monetary amounts. During code review, can someone who did not write the change recognize the new names' meaning? Can they link the names back to glossary concepts? If not, the names are not good enough yet.

### Step 5 — Maintain the Glossary as the Domain Evolves

When adding taxes, shipping fees, refunds, or new payment methods, revisit definitions: Does “Amount due” include tax yet? Does “Paid amount” deduct refunds? **When rules change, update name meanings, data contracts, and tests together.**

## 9. Common Misconceptions

| Misconception | Why it is harmful | Appropriate approach |
| --- | --- | --- |
| “Shorter names are always easier to read.” | `total` is short yet hides meaning and units | Pick names descriptive enough for their scope of use |
| “Identical names mean identical data.” | Two contexts may define “completed” differently | Verify definitions, timing, and rules |
| “Different names mean two concepts.” | `amount_due_vnd` and `amountDueVnd` differ only in convention | Maintain a 1-to-1 semantic mapping |
| “Renaming is a harmless refactor.” | Renaming columns, JSON, or events can break APIs/schemas | Respect boundaries, check clients and compatibility |
| “Technical terms can substitute for requirements.” | `balance` does not say wallet balance or debt owed | Confirm with business owners and concrete data examples |
| “Merge every `status` field into one enum.” | Payment status differs from shipping status | Separate into statuses with clear domains |
| “Having a glossary means no need to fix code.” | Names in code still cause readers to infer wrongly | Sync names, docs, data, and tests |

## 10. Practice Exercise

A course registration system has the following data:

```text
Listed tuition: 2,000,000 VND
Scholarship:      300,000 VND
Paid:             500,000 VND
```

The codebase contains names `coursePrice`, `total`, `netFee`, and `balance`. The API returns `{"total":1700000,"paid":500000,"remaining":1200000}`. Meanwhile, the UI displays three labels: “Tuition”, “Paid”, and “Remaining”.

Complete the following tasks:

1. Write **five glossary entries**: listed tuition, scholarship deduction, tuition due after scholarship, paid amount, and outstanding tuition amount. For each entry, note the definition, formula if any, unit, and matching Java/JSON/SQL names.
2. Identify the ambiguities in `total`, `netFee`, and `balance`. Propose names distinguishing 1,700,000 VND from 1,200,000 VND.
3. Write a Java method returning the **outstanding tuition amount**, validating that the scholarship does not exceed listed tuition and the paid amount does not exceed tuition due after scholarship.
4. List three test cases ensuring the new names correspond to the right data: unpaid, partially paid, and fully paid.
5. Assuming legacy clients still rely on `total`, propose a migration approach to the new name without breaking existing API consumers.

**Self-check guide:** With the data above, **tuition due after scholarship = 1,700,000 VND**, and **outstanding tuition = 1,200,000 VND**. The two values require two separate names. Java and SQL layers can differ in casing while preserving meaning. Changing the public `total` field in the API requires a compatibility step and client testing, not just renaming inside source code.

## 11. Key Takeaways

- **One business concept needs one agreed meaning**; each technical layer can represent it using its own naming convention.
- **Two different concepts must be distinguished**, especially when they differ in timing, unit, state, or formula.
- **A glossary paired with concrete examples** helps uncover synonyms, polysemy, and unclear rules.
- **Renaming does not automatically fix calculation bugs**: verify data, contracts, and every call site using the value.
- **Public names are part of integration contracts**: API or schema changes require a compatibility plan.

When vocabulary across documentation, Java, APIs, data, and UI points to clear definitions, developers can read business intent accurately without tracing the entire system. That is a vital foundation for keeping code understandable and reliably changeable.
