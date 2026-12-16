# Choosing Specialized Folds Instead of an Overloaded Accumulator

A *fold* uses an accumulator to turn a sequence of elements into a result. Because a single `reduce` call can sum, count, search, group, and build a report, developers are easily tempted to stuff **every requirement into one huge accumulator**. At first this looks like it saves array passes, but after multiple feature additions, that accumulator can turn into a centralized tangle of logic that is hard to understand and verify.

This lesson belongs to the **Folds and Aggregation** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is to learn how to recognize **computational intent** and pick the right specialized fold or traversal operation—`sum`, `count`, `some`, `every`, `find`, `groupBy`, `partition`, and so on—while also understanding when a multi-field combined accumulator remains a sound design. This is a core design skill in functional thinking: small functions, clear input/output data, and controlled state and side effects.

## 1. Context: One Order List, Several Different Questions

Suppose a system has a list of orders. Each order has an ID, customer, status, and amount in VND. The dataset in these examples has already been validated; amounts are non-negative safe integers in JavaScript, and additions do not exceed `Number.MAX_SAFE_INTEGER`.

~~~ts
type Order = Readonly<{
  id: string;
  customerId: string;
  status: "paid" | "pending" | "cancelled";
  amountVnd: number;
}>;

const orders: readonly Order[] = [
  { id: "O1", customerId: "Lan",  status: "paid",      amountVnd: 180_000 },
  { id: "O2", customerId: "Minh", status: "pending",   amountVnd:  75_000 },
  { id: "O3", customerId: "Lan",  status: "paid",      amountVnd: 400_000 },
  { id: "O4", customerId: "An",   status: "paid",      amountVnd: 1_500_000 },
  { id: "O5", customerId: "Minh", status: "paid",      amountVnd: 300_000 },
  { id: "O6", customerId: "An",   status: "cancelled", amountVnd: 900_000 }
];

const isPaid = (order: Order): boolean =>
  order.status === "paid";

const isLargePayment = (order: Order): boolean =>
  order.amountVnd >= 1_000_000;
~~~

The reporting team has four questions:

1. What is the total revenue from **paid** orders?
2. How many paid orders are there, and what are their IDs?
3. Is there any paid order worth at least 1 million VND? Which one comes first in **input order**?
4. What is the paid revenue for each customer?

Expected results: revenue **2,380,000 VND**, **4** paid orders (`O1`, `O3`, `O4`, `O5`), the first large order is `O4`, and customer totals are Lan **580,000 VND**, An **1,500,000 VND**, Minh **300,000 VND**.

These questions share the same list, yet each has a **different result shape and stopping condition**. This is a sign to consider purpose-built operations.

## 2. Signs of an Overloaded Accumulator

One implementation might cram every metric into a single `reduce`:

~~~ts
type Everything = {
  revenueVnd: number;
  paidCount: number;
  paidIds: string[];
  hasLargePaid: boolean;
  firstLargePaid: Order | undefined;
  revenueByCustomer: Map<string, number>;
};

function allInOne(input: readonly Order[]): Everything {
  return input.reduce<Everything>((acc, order) => {
    if (order.status !== "paid") return acc;

    acc.revenueVnd += order.amountVnd;
    acc.paidCount += 1;
    acc.paidIds.push(order.id);

    if (order.amountVnd >= 1_000_000) {
      acc.hasLargePaid = true;
      acc.firstLargePaid ??= order;
    }

    acc.revenueByCustomer.set(
      order.customerId,
      (acc.revenueByCustomer.get(order.customerId) ?? 0) +
        order.amountVnd
    );

    return acc;
  }, {
    revenueVnd: 0,
    paidCount: 0,
    paidIds: [],
    hasLargePaid: false,
    firstLargePaid: undefined,
    revenueByCustomer: new Map<string, number>()
  });
}
~~~

This code can produce the right numbers. Mutating `acc` is not automatically a bug either: the accumulator is created fresh inside the function and does not mutate `input`. The main problem is **cohesion of responsibilities**:

- Six state fields must be understood and maintained together inside the same callback.
- A new rule can require editing multiple branches; for instance, changing the large-order threshold means checking both `hasLargePaid` and `firstLargePaid`.
- Those two fields actually store redundant information: knowing whether `firstLargePaid` exists already answers "is there a large order?"
- Finding the first matching order continues scanning all remaining elements even after it is found; taking advantage of early stopping is difficult.
- Reusing a simple calculation like "is there a large order?" becomes coupled to the entire report structure.
- Testing individual metrics gets tied to the whole returned object. As fields are added, the interface and consumer code keep swelling.

Do not treat object size as the only criterion: an accumulator with several fields **serving a single computation** can still be great design. Look at the relationship among fields and why they must update together.

## 3. First, Classify the Computational Intent

We can use the table below to pick our tools. `map` and `filter` do not directly collapse an array into a single value like `reduce`, yet they are **specialized traversals** expressing clear intent; conceptually, many such operations can also be expressed as a form of fold.

| Question | Suitable operation | Key characteristic |
| --- | --- | --- |
| Sum of a property | `reduce` with seed `0` or `sumBy` helper | Single quantity, single addition rule |
| Count elements matching condition | `filter(...).length` or `countBy` | Output is an integer |
| Does at least one element match? | `some` | Returns boolean, can stop early |
| Do all elements match? | `every` | Returns boolean, can stop early |
| Get first matching element | `find` | Returns element or `undefined`, can stop early |
| Get list of transformed values | `map` | Preserves order, produces result array |
| Filter matching elements | `filter` | Preserves order of kept elements |
| Group by key | `groupBy` or dedicated fold into `Map` | Result is a collection of groups |
| Split into two groups | `partition` or dedicated fold | Two groups by one predicate |
| Compute related stats (sum, count) | Fold into `{sum, count}` | Accumulator has one statistical responsibility |

Two useful questions before writing a reducer: **What must the output mean?** and **must we traverse to the end to answer it?** When the answer is simple like "yes/no" or "the first element," a specialized traversal usually reads much better.

## 4. Solving the Problem with Specialized Operations

### 4.1. Filter Once, Reuse the Result for Multiple Metrics

First, create the list of paid orders with `filter`. The result is a new array; the order objects inside still share the same references, so do not mutate those objects if immutability is desired.

~~~ts
const paidOrders = orders.filter(isPaid);

const paidCount = paidOrders.length;
const paidIds = paidOrders.map(order => order.id);

const totalPaidRevenue = paidOrders.reduce(
  (sum, order) => sum + order.amountVnd,
  0
);

console.log(paidCount);        // 4
console.log(paidIds);          // ["O1", "O3", "O4", "O5"]
console.log(totalPaidRevenue); // 2380000
~~~

Here `length` satisfies the counting requirement without maintaining a `paidCount` state inside a reducer. `map` handles transforming into a list of order IDs. `reduce` handles summing amounts. Each operation has a **predictable return type**.

If a task only needs a count without keeping the filtered list, `filter(...).length` is clear though it allocates an intermediate array. We can write `countBy` to count in a single pass:

~~~ts
function countBy<T>(
  items: readonly T[],
  predicate: (item: T) => boolean
): number {
  return items.reduce(
    (count, item) => count + (predicate(item) ? 1 : 0),
    0
  );
}

console.log(countBy(orders, isPaid)); // 4
~~~

A small, well-named function keeps focus on **counting**, even though it uses `reduce` underneath.

### 4.2. `some` and `find` Express Stopping Conditions

~~~ts
const hasLargePaid = paidOrders.some(isLargePayment);
const firstLargePaid = paidOrders.find(isLargePayment);

console.log(hasLargePaid);       // true
console.log(firstLargePaid?.id); // "O4"
~~~

Both search in the **current array order**. `some` only needs to know whether at least one match exists; `find` returns the first element. They can stop calling the predicate as soon as the answer is determined, whereas standard array `reduce` still traverses all remaining present elements.

There is no need to maintain `hasLargePaid` and `firstLargePaid` separately if both questions always travel together. Once you have `firstLargePaid`, you can derive `firstLargePaid !== undefined` because every element here is an `Order` object, never `undefined`.

Early stopping also matters on large datasets: if order `O4` is the fourth out of millions of orders, `find` avoids scanning the rest. Actual performance should still be measured under real data and search conditions.

### 4.3. Dedicated Fold for Revenue by Customer

Grouping does not have a built-in `reduce` method that inherently understands "by `customerId`," so we write a fold that **only groups totals by key**:

~~~ts
function sumPaidByCustomer(
  input: readonly Order[]
): ReadonlyMap<string, number> {
  const result = input.reduce((totals, order) => {
    if (order.status !== "paid") return totals;

    totals.set(
      order.customerId,
      (totals.get(order.customerId) ?? 0) + order.amountVnd
    );
    return totals;
  }, new Map<string, number>());

  return result;
}

const revenueByCustomer = sumPaidByCustomer(orders);

console.log(revenueByCustomer.get("Lan"));  // 580000
console.log(revenueByCustomer.get("An"));   // 1500000
console.log(revenueByCustomer.get("Minh")); // 300000
~~~

The `Map<string, number>` accumulator has one responsibility: **each key holds that customer's total paid revenue**. Mutating the local `Map` inside the function is a pragmatic choice to avoid copying the entire `Map` after every order. The function does not mutate the input list and creates a fresh `Map` on each call; the `ReadonlyMap` return type prevents `set` calls through that reference at the TypeScript type-checking level (though it does not freeze the object at runtime).

If we need the **list of orders per customer**, we should write `groupOrdersByCustomer` returning `ReadonlyMap<string, readonly Order[]>`, with an appropriate accumulation rule. That is a different fold: storing orders in groups is not the same as summing group amounts.

## 5. Initial Values and Empty Collections Must Reflect the Contract

One benefit of specialized operations is that empty-set behavior is easy to observe and specify:

~~~ts
const emptyOrders: readonly Order[] = [];

const emptyPaid = emptyOrders.filter(isPaid);

console.log(emptyPaid.length); // 0
console.log(emptyPaid.map(o => o.id)); // []
console.log(emptyPaid.reduce((sum, o) => sum + o.amountVnd, 0)); // 0
console.log(emptyPaid.some(isLargePayment)); // false
console.log(emptyPaid.find(isLargePayment)); // undefined
console.log(emptyPaid.every(isLargePayment)); // true
console.log(sumPaidByCustomer(emptyOrders).size); // 0
~~~

`reduce` requires seed `0` for addition; it properly returns `0` when there are no paid orders. `some([])` returns `false`, `find([])` returns `undefined`; `every([])` returns `true` under the logical rule "no element violates the condition." If the business rule is **there must be at least one order and all must match**, write `paidOrders.length > 0 && paidOrders.every(isLargePayment)`.

Conversely, **average** has no arithmetic meaning when there are zero elements; a fold returning sum and count should yield `number | null` or an `Option/Maybe` type. These decisions are precisely why each aggregation deserves its own name and output contract rather than sticking a field like `average: 0` into a shared catch-all accumulator.

## 6. When Is a Multi-Field Accumulator the Right Choice?

**Do not split states that jointly serve a single calculation.** For example, computing the average amount needs both sum and count:

~~~ts
type MoneyStats = Readonly<{
  sumVnd: number;
  count: number;
}>;

function averagePaidOrder(
  input: readonly Order[]
): number | null {
  const stats = input.reduce<MoneyStats>(
    (acc, order) =>
      order.status === "paid"
        ? {
            sumVnd: acc.sumVnd + order.amountVnd,
            count: acc.count + 1
          }
        : acc,
    { sumVnd: 0, count: 0 }
  );

  return stats.count === 0
    ? null
    : stats.sumVnd / stats.count;
}

console.log(averagePaidOrder(orders)); // 595000
console.log(averagePaidOrder([]));     // null
~~~

Although `sumVnd` and `count` are two fields, together they represent **one intermediate quantity** for computing the average. In this situation, `{sumVnd: 0, count: 0}` is a valid empty state, while the average result for an empty set is `null`.

We can define a combining operation on statistics states:

~~~ts
const zeroStats: MoneyStats = { sumVnd: 0, count: 0 };

function combineStats(a: MoneyStats, b: MoneyStats): MoneyStats {
  return {
    sumVnd: a.sumVnd + b.sumVnd,
    count: a.count + b.count
  };
}

console.log(
  combineStats(
    { sumVnd: 180_000, count: 1 },
    { sumVnd: 400_000, count: 1 }
  )
); // { sumVnd: 580000, count: 2 }
~~~

Within safe integer bounds, `combineStats` has a **Monoid**-like structure: the combining operation is mathematically associative, with `zeroStats` as the identity element. This allows computing statistics per partition and merging results. With floating-point numbers, addition order can introduce rounding errors, so precision requirements must be checked.

Situations that generally justify a **single pass with a composite state**:

- The fields form **a cohesive domain concept** (sum and count for an average; `min`, `max`, `count` for a well-defined statistics summary).
- The data is a single-read stream, or re-reading is very expensive.
- Statistics from multiple partitions must be merged under a defined rule.
- Pass count and intermediate allocations have actually been measured as a bottleneck.

In those cases, **give the statistics type a clear name** and **extract the reducer into its own function**. Combining state should be grounded in cohesion or performance requirements, rather than assuming "one pass is always better."

## 7. API Design: Replacing a Giant Accumulator with Small-Contract Functions

Specialized functions can be reused across many reports. For example, `sumBy` only needs elements and how to select a numeric value:

~~~ts
function sumBy<T>(
  items: readonly T[],
  select: (item: T) => number
): number {
  return items.reduce(
    (sum, item) => sum + select(item),
    0
  );
}

const paid = orders.filter(isPaid);
const paidRevenue = sumBy(paid, order => order.amountVnd);

console.log(paidRevenue); // 2380000
~~~

A good `sumBy` has a simple contract: returns `0` on empty input; does not mutate data; maps each element to a number and sums them. It knows nothing about `Order`, `customerId`, or report names.

For grouping, function names can reveal both **key and result type**, like `sumPaidByCustomer`. You do not need to build a system of hyper-general combinators to reuse everywhere; premature generalization can make code harder to read.

A report structure can compose small functions:

~~~ts
type RevenueReport = Readonly<{
  paidRevenueVnd: number;
  paidOrderCount: number;
  firstLargePaidId: string | null;
  byCustomer: ReadonlyMap<string, number>;
}>;

function createRevenueReport(
  input: readonly Order[]
): RevenueReport {
  const paid = input.filter(isPaid);

  return {
    paidRevenueVnd: sumBy(paid, o => o.amountVnd),
    paidOrderCount: paid.length,
    firstLargePaidId: paid.find(isLargePayment)?.id ?? null,
    byCustomer: sumPaidByCustomer(paid)
  };
}
~~~

Notably, `createRevenueReport` **composes results** instead of re-implementing every condition and addition inside a single callback. This function acts as an orchestrator assembling the report; individual calculations can still be tested independently.

Because `sumPaidByCustomer` also checks `isPaid`, passing already-filtered `paid` makes that check computationally redundant yet keeps the function **correct for any input**. If repeating that check ever becomes a significant cost, you can explicitly split out `sumByCustomer(ordersAlreadyPaid)` whose precondition is documented in its contract; avoid optimizations that obscure processing scope.

## 8. Do Not Equate Specialization with Minimal Pass Count

A giant accumulator has one potential advantage: computing multiple metrics in a single pass. Yet a single pass **does not automatically mean** faster or more maintainable.

For `n` orders and a fixed number of metrics, running a few `filter`, `map`, and `reduce` calls usually remains **O(n)** complexity. Still, there is a constant time factor, intermediate array allocations, and multiple traversals. When datasets are huge, measure rather than guess.

On the other hand, `some`, `every`, and `find` can **stop early**; merging them into a `reduce` that always traverses everything forfeits that benefit. Folding into a locally mutable `Map` generally uses less memory than copying the `Map` at every step; using local state updates does not have to compromise purity at the function boundary.

| Criterion | Multiple specialized operations | One combined fold |
| --- | --- | --- |
| Intent of each step | Clear from function name and return type | Must read state and entire callback |
| Changing an independent rule | Usually localized | Can affect multiple fields |
| Reuse and testing | Easy to split by behavior | Requires isolating fields or integration tests |
| Traversal passes | Potentially multiple | Usually single pass |
| Intermediate memory | Depends on `filter`, `map`, result structures | Depends on accumulator size |
| Early stopping | Supported by `some`, `find`, `every` | `Array.reduce` does not stop early directly |
| Best suited for | Independent queries, typical datasets | Cohesive metrics, single-pass streams, measured performance limits |

If data is an async stream, consider single-pass traversal and appropriate stream-processing functions; `Array` methods cannot be applied verbatim. With *lazy evaluation*, transformations can execute only as elements are consumed, reducing intermediate arrays; however, make sure you understand the exact semantics of the library or language in use.

## 9. Connections to Functional Programming Concepts

**Pure functions and immutability.** A good aggregation function produces outputs depending solely on inputs, never mutates caller data, and triggers no I/O. Callbacks inside `reduce` can still log, call APIs, or mutate global variables: using functional syntax does not automatically guarantee purity. Local state owned by the function can be mutable as long as no observable side effect leaks out.

**Higher-order functions and composition.** `filter(isPaid)`, `find(isLargePayment)`, `sumBy(paid, selectAmount)` take functions as arguments. Composing them lets you reuse predicates and selectors and test each part. Avoid writing complex anonymous functions just to avoid naming declarations.

**Recursion and folds.** In pure functional languages, a fold can be defined recursively over list structure: empty returns the seed, non-empty recurses with the new state. In JavaScript/TypeScript, `reduce` is an idiomatic approach that avoids manually managing recursion depth.

**Functor/Monad.** `map` expresses mapping within a structure; `flatMap` chains transformations returning lists. These concepts are distinct from the design choice of "one accumulator vs. specialized operations," though all encourage structured data flow. Do not drag Monads into a revenue report unless the problem genuinely calls for managing complex computational contexts.

**Side effects at the boundary.** Fetching orders from a database and exporting a report are I/O; keep filtering, counting, searching, and grouping as independent computation functions and perform I/O in an outer orchestration layer. That way small aggregations can be tested with static data.

## 10. How to Decide in a Real Project

When you are about to write a `reduce` containing many fields, review in order:

1. **List the business questions.** Which return booleans, elements, lists, totals, or grouped tables?
2. **Choose the closest-matching operation.** Use `some` for existence, `find` for first match, `every` for universal checks, `map` for transforms, `filter` for selection; write `sumBy`, `countBy`, or grouped folds when needed.
3. **Evaluate cohesion.** `sum` and `count` form a cohesive state for computing an average; `firstLargePaid` and `hasLargePaid` may be redundant; revenue by customer is an independent grouping task.
4. **Specify seeds and empty behavior.** Empty sum returns `0`; empty search returns `undefined`/`null`; empty average is undefined; `every([])` returns `true`.
5. **Enforce state boundaries.** Create a fresh seed on every call for objects or arrays, never mutate caller data, and avoid side-effecting callbacks.
6. **Optimize based on measurements.** If a pipeline creates too many intermediates or data strictly permits one pass, merge related operations into a named reducer with a clean interface.

Distinguish **composition** from **cramming all logic into one place**. Composition allows each transformation to keep its own responsibility, while a higher-level function combines results into a complete report.

## 11. Applied Exercises

**Exercise 1 — Choosing operations.** Using the `orders` array from the beginning of the lesson, express each requirement clearly: (a) whether any order is pending; (b) the ID of the first cancelled order; (c) the list of all paid order IDs; (d) the total amount of paid orders.

**Exercise 2 — Spot redundant state.** A reducer has fields `count`, `sum`, and `average`, computing `average = sum / count` on every element. Which field can be deferred until the end? State how to handle the empty case.

**Exercise 3 — Early stopping behavior.** Write examples using `some` and `reduce` to check whether a list contains any negative number. If a negative number is near the start of the list, how do the two approaches differ?

**Exercise 4 — Intentional single pass.** Suppose you have a single-read stream of one million transactions. You need both the sum and count of valid transactions to calculate the average. Design the state type, seed, and update function. Explain why these two fields belong together in one accumulator.

**Check hints:** Exercise 1: `orders.some(o => o.status === "pending")`, `orders.find(o => o.status === "cancelled")?.id`, `orders.filter(isPaid).map(o => o.id)`, `sumBy(orders.filter(isPaid), o => o.amountVnd)`; Exercise 2: remove `average` from the accumulator and divide only at the end when `count > 0`; Exercise 3: `some` can stop as soon as it sees a negative number while `reduce` traverses everything; Exercise 4: use `{sum:0,count:0}` and update both fields for each valid transaction.

---

**Takeaway:** The essential skill is not using `reduce` for everything, but **choosing the operation that accurately expresses intent**. Specialized operations reduce accumulator responsibilities and make result types and stopping conditions explicit; a multi-field accumulator remains sound when fields form a cohesive calculation or address a concrete performance reason.
