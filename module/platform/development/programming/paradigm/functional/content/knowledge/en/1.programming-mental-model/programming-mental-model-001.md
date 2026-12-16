# What Is Functional Programming and What Idea Does It Organize Programs Around?

## Objectives

After this lesson, you can explain functional programming (FP) from the perspective of **transforming data with functions**, distinguish between results and side effects, recognize common principles, and evaluate when this style is useful in real-world applications.

## 1. The Central Idea

Functional programming is a style of building programs by combining functions to compute values. Instead of describing a sequence of operations that mutate shared state, we strive to express **how inputs are transformed into outputs**. A function can be passed to another function, returned as a result, or composed with other functions to form a larger transformation.

For example, the problem of calculating the total amount of paid orders can be described as three transformations: filter valid orders → extract amounts → sum them up. Each transformation can be verified independently.

```java
record Order(boolean paid, long amount) {}

long totalPaid(List<Order> orders) {
    return orders.stream()
            .filter(Order::paid)
            .mapToLong(Order::amount)
            .sum();
}
```

`totalPaid` does not modify the input list; it only computes a result from the values it receives. However, using `stream()` by itself **does not guarantee** that the entire program is purely functional: a lambda that calls an external API or mutates a shared variable still has side effects.

## 2. Principles That Form the Functional Style

| Principle | How to Understand It | Typical Benefits |
| --- | --- | --- |
| Pure function | Same inputs yield the same output and cause no observable side effects | Easy to test, reason about, and reuse |
| Immutability | Do not mutate existing values; create new values when needed | Reduces bugs caused by shared state |
| Higher-order function | A function that takes a function or returns a function | Separates orchestration logic from business rules |
| Function composition | Combine small transformations | Easy to read and extend processing pipelines |
| Expressions and declarative style | Focus on the value of the computation | Reveals the intent of the algorithm |

These principles support one another, but they are not binary conditions for labeling a language. Java, JavaScript, or Python can all apply a functional style even though they are not purely functional languages. Haskell goes further in representing and controlling side effects through its type system.

## 3. Organizing Programs into a Computational Core and a Side-Effect Boundary

A practical architecture often separates two responsibilities:

1. **Computational core:** functions that take data, apply business rules, and return results. Strive to keep this core pure and easy to test.
2. **Interaction boundary:** reading databases, making HTTP calls, getting the current time, writing logs, or sending notifications. These operations inherently have side effects and need to be managed explicitly.

For example, a discount calculation function can be tested without spinning up a server or database:

```java
long discountedPrice(long original, int percent) {
    if (original < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Invalid price or percent");
    }
    return original * (100 - percent) / 100;
}
```

This function assumes the amount and percentage are within bounds that avoid `long` overflow during multiplication; a real monetary system should have a rounding policy and an appropriate numeric type such as `BigDecimal`. Stating assumptions explicitly is an important part of functional thinking: results can be understood from data and rules without having to track down hidden state.

## 4. Contrasting with State-Mutating Style

```java
// Style based on a local accumulator variable
long total = 0;
for (Order order : orders) {
    if (order.paid()) total += order.amount();
}

// Style describing a chain of transformations
long totalFunctional = orders.stream()
        .filter(Order::paid)
        .mapToLong(Order::amount)
        .sum();
```

Both styles can be correct and readable depending on the context. A local `total` variable is not necessarily dangerous; greater risk usually comes from **mutable shared state** or hidden effects. FP provides tools to control these dependencies, but it does not require every loop to be converted into a pipeline.

## 5. Limitations and Trade-offs

Not every transformation should create copies of large data structures. An overly long chain of `map` and `filter` calls can be hard to debug; recursion without tail-call optimization can cause a stack overflow; lazy evaluation can make execution timing harder to see. In Java, side effects inside parallel streams are especially error-prone. You should weigh clarity, performance, resources, and team skills rather than treating FP as an absolute set of rules.

In subsequent lessons, we will dive deeper into pure functions, immutability, higher-order functions, composition, recursion, lazy evaluation, Functor, and Monad. Abstract concepts like Functor/Monad should be understood through composition laws and how they represent computational contexts, not just by their names.

## 6. Self-Check

1. Is a function that calls `System.currentTimeMillis()` without taking time as a parameter pure? Why or why not?
2. If a stream pipeline uses `peek` to mutate input objects, what makes reasoning and parallel execution harder?
3. Split the workflow "read order → calculate price → save invoice" into a computational core and a side-effect boundary.

**Hint:** A pure function requires its output to be determined by its inputs and to produce no observable side effects. The system clock and updating external objects are dependencies that need to be made explicit or carefully controlled.
