# Reading Code from a Newcomer's Perspective

> **Chapter:** Readability  
> **Module:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`) — understand the properties that determine whether source code is reliable, easy to understand, and easy to change.

## Learning Objectives

After this lesson, you can:

1. Read an unfamiliar piece of code with a **behavioral goal**, rather than trying to memorize all syntax or project structure at once.
2. Identify **inputs, outputs, state, side effects, dependencies, boundary conditions**, and the business rules implemented by the code.
3. Distinguish **what can be proven from code**, **assumptions to verify**, and **questions lacking evidence**.
4. Explain a Java flow in plain language, trace concrete cases by hand, and spot ambiguity-prone areas.
5. Record concise onboarding notes sufficient for safe edits while proposing evidence-based readability improvements.

## 1. “Readable” Must Be Judged from Someone Who Does Not Know the Code

Original authors usually remember why a variable got its name, why an `if` branch exists, or which calls have side effects. A newcomer taking over the code lacks that context and must answer basic questions:

- What is this feature responsible for, who calls it, and what counts as a valid outcome?
- Which data enters, how is it transformed, and where does it go?
- Which rules come from business requirements, and which are technical details?
- What happens on abnormal inputs, failed external calls, or duplicate user actions?
- If I modify one condition, what else could be affected?

**Readability** is how easily a reader can build an **accurate** mental model of the code's behavior and intent. It relates closely to *understandability*, yet is not synonymous with short statements or familiar syntax alone. Short code that forces readers to guess hidden assumptions can be harder to read than longer code that states boundaries and rules clearly.

The goal when taking over code is to **understand accurately enough to do the job**, not to immediately judge the author or rewrite every style preference.

### Cognitive Cost of a Code Snippet

| What the reader must do | High-effort signs | Fast-comprehension signs |
| --- | --- | --- |
| Identify intent | Methods `run()`, `doIt()`, variables `x`, `tmp` | Purpose-stating names: `calculateAmountDue()`, `expiresAt` |
| Follow control flow | Deeply nested branches, scattered `return` statements | Clear conditions and easy-to-find exit points |
| Track data | One variable mutated repeatedly, unclear units | Intermediate values with clear names and units |
| Track side effects | Data reads, DB writes, and network calls mixed together | Visible boundary between calculation and I/O |
| Check assumptions | “Everyone knows” inputs are valid | Explicit contracts, validation, and boundary examples |
| Find context | Logic depends on hidden methods and global state | Dependencies passed explicitly via parameters/constructors |

These signs are **not absolute laws**. An inherently complex algorithm does not become simple just by renaming variables; conversely, splitting into too many methods forces readers to hop files continuously. Evaluate understandability by **actual reading work**.

## 2. Set a Reading Goal Before Inspecting Line by Line

Newcomers easily fall into two extremes: reading aimlessly from top to bottom, or immediately refactoring the first unfamiliar line they see. Before diving deep, define the question you need answered.

For example, suppose you are asked: “Verify how the system calculates checkout totals for VIP customers when a promo code is applied.” Your reading goals are:

1. Locate the method that actually computes the amount.
2. Find eligibility conditions, calculation order, and rounding rules.
3. See where the resulting amount is passed and persisted.
4. Identify gaps lacking evidence to ask the business owner.

You do not yet need to understand the entire framework, authentication system, or deployment config if they do not affect the question at hand. However, widen your scope whenever you spot a dependency that could alter the outcome.

**The unit of reading** should be a vertical slice of behavior: from entry point and inputs, through core rules, to outcomes or side effects. Readers can sketch:

~~~text
Feature invocation
      ↓
Entry point / caller
      ↓
Primary responsible method
      ↓
Calculations and decisions
      ↓
External calls / data writes
      ↓
Observable outputs, errors, and state
~~~

This flow helps decide **what to read next** instead of wandering randomly through the directory tree.

## 3. Running Example: Onboarding Onto a Java Checkout Snippet

Suppose you recently joined a team and were asked to study the `checkout` method. Below is a hypothetical example written for practicing reading and spotting missing information. `Customer`, `Line`, `Payment`, and `Order` are declared concisely so contracts stand out:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.List;

record Customer(long id, boolean vip, String paymentToken) {}
record Line(long unitPriceVnd, int quantity) {}
record Payment(String reference) {}
record Order(long customerId, long amountVnd,
             Instant paidAt, String paymentReference) {}
record Receipt(String paymentReference, long amountVnd) {}

interface PaymentGateway {
    Payment charge(String paymentToken, long amountVnd);
}

interface OrderStore {
    void save(Order order);
}

final class CheckoutService {
    private final PaymentGateway gateway;
    private final OrderStore store;
    private final Clock clock;

    CheckoutService(PaymentGateway gateway, OrderStore store, Clock clock) {
        this.gateway = gateway;
        this.store = store;
        this.clock = clock;
    }

    Receipt checkout(Customer customer, List<Line> lines, String code) {
        long s = 0L;

        for (Line line : lines) {
            s += line.unitPriceVnd() * line.quantity();
        }

        if (customer.vip() && s > 1_000_000L) {
            s = s * 90 / 100;
        }
        if ("SAVE50".equals(code)) {
            s -= 50_000L;
        }

        Payment payment = gateway.charge(customer.paymentToken(), s);
        store.save(new Order(
                customer.id(), s, Instant.now(clock), payment.reference()));

        return new Receipt(payment.reference(), s);
    }
}
~~~

This snippet is short, yet a newcomer must still reconstruct quite a bit of meaning. Rather than starting by renaming `s`, read through the following information layers.

### 3.1. Read the “Frame” First: Signature and Dependencies

From the signature:

~~~java
Receipt checkout(Customer customer, List<Line> lines, String code)
~~~

we learn the **typed inputs** are a customer, a list of order lines, and a promo code; it returns a `Receipt`. Yet we do not yet know whether `customer` can be `null`, whether `lines` can be empty, whether negative quantities are valid, or whether `code` is case-sensitive.

From the constructor and fields:

~~~java
private final PaymentGateway gateway;
private final OrderStore store;
private final Clock clock;
~~~

we see the method can **call a payment system**, **save orders**, and **read time**. Here `final` only means the references to dependencies cannot be reassigned; it **does not guarantee the dependencies themselves are immutable or thread-safe**.

There is no need to open every dependency class immediately. Simply note that `checkout` produces side effects and that `PaymentGateway.charge` and `OrderStore.save` contracts must be checked when evaluating failures or retries.

### 3.2. Read Control Flow as Plain Sentences

We can paraphrase the current order faithfully:

1. Initialize `s` to 0.
2. Iterate over lines, adding `unitPriceVnd × quantity` into `s`.
3. If the customer is VIP **and the initial total exceeds 1,000,000 VND**, compute `s × 90 / 100`.
4. If the code equals `"SAVE50"`, subtract 50,000 VND.
5. Call `gateway.charge` with the payment token and discounted amount.
6. Upon receiving `Payment`, save an `Order` with the timestamp from `clock`.
7. Return a `Receipt` containing the payment reference and amount.

This is **behavior observed from code**, not proof that it matches business policy. If real policy says “1,000,000 or more”, `>` might need changing to `>=`; however, newcomers must not invent specifications from intuition alone.

### 3.3. Record Data Names and Meanings

| Expression in code | Confirmed meaning | Open questions |
| --- | --- | --- |
| `s` before VIP check | Sum of `unitPriceVnd() * quantity()` | Does price already include tax/fees? Are negative quantities allowed? |
| `s > 1_000_000L` | Applies VIP discount only when subtotal is **strictly greater than** threshold | Does policy include the exact threshold? |
| `s * 90 / 100` | Retains 90% via integer arithmetic | Is truncation rounding specified? Can `s * 90` overflow? |
| `"SAVE50".equals(code)` | Exact case-sensitive match; `code = null` yields `false` | Should whitespace trimming or case normalization apply? |
| `gateway.charge(..., s)` | Invokes payment with value `s` | On timeout, did the charge happen? Is there idempotency? |
| `store.save(...)` | Saves order after successful charge in current flow | If save fails, how is the payment state handled? |

Do not write vague notes like “`s` is total money”. Because `s` changes meaning after each discount, distinguish **subtotal**, **post-VIP amount**, and **amount due**. Using one variable for three stages forces readers to track assignment history.

## 4. Trace Concrete Data to Verify Understanding

An effective reading technique is tabulating a few inputs and **calculating by hand in exact statement order**. Do not start with the gnarliest cases.

With `Line(1_100_000L, 1)`, VIP customer, and code `SAVE50`:

~~~text
initial s               = 0
s after summing lines   = 1,100,000
VIP: 1,100,000 > 1,000,000 → true
s after VIP             = 1,100,000 × 90 / 100 = 990,000
SAVE50                  = 990,000 - 50,000 = 940,000
gateway.charge(..., 940,000)
store.save(..., 940,000)
Receipt(..., 940,000)
~~~

Observed behavior table (assuming dependencies succeed):

| Initial total | VIP | Code | Amount sent to `charge` | Notable observations |
| ---: | :---: | --- | ---: | --- |
| 900,000 | Yes | None | 900,000 | Below VIP threshold |
| 1,000,000 | Yes | None | 1,000,000 | Exact threshold gets no discount due to `>` |
| 1,100,000 | Yes | `SAVE50` | 940,000 | VIP percentage first, then flat deduction |
| 30,000 | No | `SAVE50` | -20,000 | Current code can pass a negative amount to gateway |
| 1,100,000 | No | `SAVE50` | 1,050,000 | Flat code applies for non-VIP |

In this table, **-20,000** is the visible arithmetic result; it does not mean `PaymentGateway` will accept negative numbers. We do not yet know whether the gateway throws, rejects, or clamps it. That is a **gap to verify**, while also showing why input validation must be checked.

Beyond sample values, walk through key boundaries:

- `lines = null`, empty list, `null` elements, `quantity = 0` or negative.
- Totals just below, equal to, and just above the VIP threshold.
- Codes `save50`, `" SAVE50 "`, empty string, and `null`.
- Quantities or unit prices large enough to overflow `long` multiplication or addition.
- Gateway error, store error, call timeout, request cancellation, or duplicate submission.

Not every case has to be supported. **What matters is knowing how the program currently handles them and what the expected contract is.**

## 5. Read in Three Layers: Facts, Assumptions, and Questions

When unfamiliar with a project, keep a brief note table to avoid turning guesses into facts:

| Category | Example | How to phrase |
| --- | --- | --- |
| **Fact from code** | `store.save` follows `gateway.charge` | “In this flow, saving the order occurs after `charge` returns.” |
| **Assumption to verify** | Gateway might reject negative amounts itself | “Have not checked `PaymentGateway` contract or tests yet.” |
| **Business question** | Should VIP at exactly 1,000,000 get the discount? | “Needs check against policy or product owner.” |
| **Visible risk** | Amount can become negative before calling gateway | “Need to confirm valid inputs and floor policy.” |
| **Unverified scope** | Same request retried after timeout | “Duplicate-charge prevention mechanism is unknown.” |

This note style is especially valuable during code review or handoffs. The next reader knows **what is verified** and avoids wasting time separating facts from guesses.

### Reading Code Does Not Mean Understanding the Whole System

Types and method names let you form hypotheses, yet do not prove:

- Whether `save()` commits immediately, runs inside a transaction, or writes only to a cache;
- Whether `charge()` is idempotent, synchronous, or makes a live network call;
- Whether `clock` uses UTC or local time zone when formatting for users;
- Whether `Receipt` is exposed directly on a public API or transformed further.

To conclude, inspect **related contracts and implementations**, existing tests, or runtime behavior in a safe environment. In this exercise, we keep those points as open questions because no actual repository implementation accompanies the example.

## 6. Finding a “Path” Through Code Without Reading Aimlessly

When opening a large codebase, follow this sequence:

1. **Locate the entry point:** endpoint, command, scheduled job, or event triggering the feature.
2. **Find where business decisions occur:** conditionals, formulas, or state-transition rules; search by feature name and concrete call sites.
3. **Follow data flow:** where inputs are created, validated, or transformed; where outputs go.
4. **Follow side effects:** DB writes, notifications, API calls, state updates, file writes, or event emissions.
5. **Read dependency contracts:** return types, thrown exceptions, preconditions, retryability, and transactions.
6. **Cross-check tests and runtime behavior:** confirm happy paths, errors, and edge cases; spot missing test coverage.
7. **Summarize the path and risks:** enough to pinpoint edit locations, conditions that must hold, and unproven areas.

Use a small diagram instead of keeping everything in working memory:

~~~mermaid
flowchart TD
    A["Caller requests checkout"] --> B["CheckoutService.checkout"]
    B --> C["Sum order lines"]
    C --> D["Evaluate VIP and promo code"]
    D --> E["PaymentGateway.charge"]
    E --> F["OrderStore.save"]
    F --> G["Return Receipt"]
    E -. "Error / timeout: unknown contract" .-> U["Needs verification"]
    F -. "Save fails after payment" .-> U
~~~

Do not dive straight into infrastructure details if your goal is reading discount formulas. Still, **handoff points to payment and persistence** must be noted because a small change there can have major consequences.

### When Should You Read Another File?

Use this question to decide:

> “Could information in that other file change my conclusion about inputs, outputs, or side effects?”

If yes, read the specific contract or call site involved. If no, note the link and return to your current scope. This keeps you from getting lost across the entire dependency graph unnecessarily.

## 7. Reading Control Flow and Failure Cases

For newcomers, happy paths are usually easier to spot than failure exits. When reading a method, check these side by side:

| Dimension | Observation questions |
| --- | --- |
| Normal case | What does the method return, and which state is updated? |
| Boundary conditions | `>` or `>=`? How do 0, negatives, empty, and `null` behave? |
| Exceptions | Which calls can throw? Are errors swallowed, translated, or retried? |
| Partial side effects | What was already persisted/sent before a later step failed? |
| Repetition & concurrency | Can two close calls share mutable state or duplicate side effects? |
| Resources | Who owns and closes files, connections, transactions, or locks? |

In the example, if `gateway.charge` throws an exception, the visible flow **skips `store.save` and returns no `Receipt`**. Yet if `charge` succeeded on the remote side right before a network error, true state still requires reconciliation; seeing an exception alone does not prove the payment failed.

If `store.save` throws after `charge` returns, the method likewise returns no `Receipt` while a payment side effect may already have happened. That is a major reason to understand **operation ordering**, even when your initial task is only reading code without editing.

Regarding concurrency, never assume `final` implies thread safety. Inspect stateful dependencies, object lifetimes, and uniqueness constraints. Here `s` is local to each invocation, whereas `gateway` and `store` may be shared.

## 8. Signs That Confuse Newcomers

### 8.1. Names That Hide Roles

`s`, `tmp`, or `handle()` force readers to deduce roles from surrounding lines. Clearer names might be `subtotalVnd`, `vipDiscountedVnd`, and `amountDueVnd`. Renaming improves readability when the new name **matches exact semantics at every point of use**; an overconfident wrong name is more dangerous than a short one.

### 8.2. Variables Mutated Repeatedly

When `s` starts as pre-discount subtotal, becomes post-VIP amount, and ends as post-coupon amount, readers must track which “version” it currently holds. Distinct named steps often help readers trace a calculation along a causal chain:

~~~java
long subtotalVnd = sumLines(lines);
long afterVipVnd = applyVipDiscount(subtotalVnd, customer.vip());
long amountDueVnd = applyCoupon(afterVipVnd, code);
~~~

These three helpers are merely **suggested phrasing**, without implementations or claims about how discounts should be deducted. Preserve existing behavior deliberately or confirm business changes before applying in production.

### 8.3. Unnamed Constants or Unclear Origins

`1_000_000L`, `90`, `100`, and `50_000L` reveal mechanics without stating **rationale**, units, or how policy changes. Naming `VIP_THRESHOLD_VND` clarifies intent, while thresholds and percentages must still be verified against business rules. You do not need to move every number into config files; pick a single reasonable source of truth.

### 8.4. Mixed Responsibilities

`checkout` computes totals, charges payment, and persists orders all together. Readers cannot easily verify the pricing formula without worrying about external dependencies. Separating **pure calculation logic** from **side-effect orchestration** can clarify responsibility boundaries and simplify testing.

However, splitting into dozens of middleman layers just to avoid a long method can worsen **end-to-end flow readability**. Units should follow meaningful responsibilities, not merely line count.

### 8.5. Rationales That Cannot Be Deduced from Syntax

For example, why must VIP apply before the promo code? That might be a business decision or a bug. Good comments explain **confirmed reasons and rules**; comments like `// 10% off` right above `s = s * 90 / 100` merely repeat what is visible.

Comments and documentation risk drifting out of date. When code and comments disagree, investigate instead of assuming the comment is right.

## 9. From Reading to Improving: Evidence-Based Incremental Edits

When a newcomer makes a small change, the priority should usually be **minimizing edit risk**, not redesigning the entire module. A sensible workflow:

1. **Describe current behavior:** record inputs and exact amounts computed by the current code.
2. **Verify specification:** check VIP thresholds, discount ordering, rounding, minimum totals, and payment failure handling.
3. **Write characterization/regression tests:** separate tests documenting “current legacy behavior” from tests specifying “desired new behavior”.
4. **Apply readability improvements:** unit-qualified names, clearly bounded calculation helpers, and narrower side-effect scope if appropriate.
5. **Fix domain bugs per confirmed requirements:** e.g. blocking negative totals or changing `>` to `>=`; treat these as behavioral changes rather than sneaking them into a refactor.
6. **Re-verify behavior and integration boundaries:** especially charge/save results, errors, retries, and external system impacts.
7. **Write handoff notes:** state what was verified, what changed, and remaining limitations.

Distinguish change types clearly:

| Change type | Example | Success criteria |
| --- | --- | --- |
| **Behavior-preserving refactor** | Rename `s` to `amountDueVnd` at its exact use site, extract formula without changing results | Valid inputs produce identical outcomes and side effects |
| **Correctness fix** | Block negative totals, guard overflow, change `>` to `>=` per policy | Backed by updated spec and tests proving expected rules |
| **Integration design change** | Manage payment/order saving with durable states and idempotency | Resolves identified failure/duplication scenarios, verified with integration tests |

This prevents a common onboarding mistake: seeing “messy” code and changing several things at once so reviewers cannot tell readability cleanup from behavioral changes.

## 10. Reading Code Together with Tests to Reduce Guesswork

When tests exist, treat them as **supporting evidence**, not an infallible spec. A test may reflect outdated behavior or omit critical cases. Inspecting tests and production code side by side helps ask sharper questions.

For `checkout`, a test matrix should target what needs verification:

| Input / scenario | Observation needed | Evidence type |
| --- | --- | --- |
| VIP with total exactly 1,000,000 VND | Current code does not apply VIP discount | Confirmed by arithmetic and characterization test |
| VIP above threshold + `SAVE50` | Applies VIP first, then subtracts 50,000 | Confirmed with fake gateway and passed amount |
| Subtotal 30,000 + `SAVE50` | Can pass -20,000 to gateway | Must check payment gateway limits and contract |
| `gateway.charge` fails | Is `store.save` skipped? | Test with fake gateway throwing exception |
| `store.save` fails | Consequences after successful charge? | Requires integration analysis and reconciliation strategy |
| Two identical requests close together | Could customer be charged twice? | Must verify idempotency in storage/payment layers |

The JUnit 5 test below illustrates **testing one observable behavior** with simple fakes, without hitting a live gateway. Records and interfaces match the Java example above:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;

class CheckoutReadingTest {
    @Test
    void recordsAmountSentToGateway() {
        AtomicLong charged = new AtomicLong(Long.MIN_VALUE);

        PaymentGateway gateway = (token, amountVnd) -> {
            charged.set(amountVnd);
            return new Payment("test-reference");
        };

        OrderStore store = order -> {
            assertEquals(940_000L, order.amountVnd());
        };

        CheckoutService checkout = new CheckoutService(
                gateway, store, Clock.systemUTC());

        Receipt receipt = checkout.checkout(
                new Customer(1L, true, "dummy-token"),
                List.of(new Line(1_100_000L, 1)),
                "SAVE50");

        assertEquals(940_000L, charged.get());
        assertEquals(940_000L, receipt.amountVnd());
    }
}
~~~

Such a test helps newcomers confirm the **exact amount crossing the `PaymentGateway` boundary**. It **does not prove** the real gateway succeeded, data committed durably, or the discount policy is right. Those conclusions require integration tests and business contract confirmation.

There is no need to write tests for every single line. Pick scenarios that illuminate boundaries, assumptions, and edit risks.

## 11. Concise Code Onboarding Note Template

After reading, try writing a note a colleague unfamiliar with the snippet can understand immediately:

> **Purpose:** `CheckoutService.checkout` sums order lines, applies VIP discount and `SAVE50`, sends the amount to the gateway, saves the order, and returns a receipt.  
> **Inputs:** `Customer`, `List<Line>`, `code`; no input validation seen in this method.  
> **Observed rules:** VIP applies when subtotal exceeds 1,000,000 VND; integer arithmetic multiplies by 90 / divides by 100; `SAVE50` subtracts after VIP.  
> **Side effects:** `gateway.charge` before `store.save`; timestamps read from `Clock`.  
> **Risks / open questions:** negative totals or overflow; exact-threshold rule; post-charge timeouts; save failures; duplicate retries.  
> **Evidence still needed:** pricing policy, boundary tests, gateway/store contracts, and idempotency mechanism.

This template is short yet separates **what code currently does** from **what remains unknown**. A note saying only “Code is messy, needs cleanup” forces the next newcomer to analyze everything from scratch.

### Handoff Recipient Checklist

- [ ] I can state the method's function in one or two sentences without relying on its name.
- [ ] I know inputs, outputs, mutated states, and side-effecting calls.
- [ ] I have traced at least one success case and one failure case.
- [ ] I checked key boundaries, especially `null`, empty, 0, thresholds, and large values.
- [ ] I know what is proven by code versus what is only an assumption.
- [ ] I know which files, contracts, or tests to read next to verify assumptions affecting my edit.
- [ ] I can identify one justified improvement and how to verify behavior stays intact.

## 12. Common Misconceptions When Taking Over Code

**“I must read the entire project before touching one method.”** Reading by behavioral slices is usually far more effective. Expand along dependencies that directly affect outputs or side effects.

**“A method name tells everything it does.”** `checkout` may calculate totals, charge payments, and save records; verify actual behavior from implementation and contracts.

**“Fewer lines of code means easier maintenance.”** One variable overloaded with multiple meanings and implicit decisions can make a few short lines very hard to follow.

**“Comments and tests are always the absolute source of truth.”** They are evidence to cross-check against specs and running behavior; they can be stale or miss cases.

**“Seeing an odd condition means it's definitely a bug.”** Counterintuitive conditions may reflect real business rules. Document, trace boundary cases, and verify before changing.

**“Renaming and extracting methods are enough to make code right.”** Those improve readability when done well, yet do not fix wrong policies, overflows, inconsistent side effects, or missing authorization.

**“Getting one case to pass means I understand it.”** You must inspect failure cases, boundaries, and how data travels across dependencies to build a reliable mental model.

**“Newcomers ask lots of questions because they aren't skilled enough.”** If code repeatedly forces newcomers to guess units, responsibility scope, and hidden assumptions, that is a useful signal to improve the system's readability.

## 13. Self-Check

1. When assigned to fix an unfamiliar method, what are the first three questions you should clarify? Why avoid opening every dependency file immediately?
2. In the `checkout` example, what different meanings does `s` represent across stages? Propose names that help readers follow along.
3. Under the current code, does a VIP customer with a subtotal of exactly 1,000,000 VND receive the discount? Why is that alone insufficient to conclude the code is buggy?
4. With a subtotal of 30,000 VND and `SAVE50`, what amount is passed to the gateway? What else needs checking?
5. When `gateway.charge` succeeds yet `store.save` fails, which contracts or tests must a reader inspect before editing?
6. Contrast one **fact**, one **assumption**, and one **business question** based on the snippet in section 3.
7. A comment says “Coupon applies before VIP” while code applies VIP first. How would you resolve this contradiction?
8. Why should changing `>` to `>=` not be treated as a pure refactor?
9. Design two test cases helping newcomers understand the payment/persistence boundary without calling a live payment gateway.
10. Write a five-sentence handoff summary covering purpose, data flow, observed rules, side effects, and remaining unknowns.

## Key Takeaways

**Good code reading means reconstructing behavior and responsibility boundaries with evidence.** Start from a goal, follow inputs → decisions → side effects → outputs, trace concrete data by hand, inspect failure paths, and clearly separate known facts from items needing verification. When newcomers can understand and verify changes without excessive guesswork, readability has become a practical quality attribute.
