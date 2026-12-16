# Infinite sequences and finite consumption conditions

Can a sequence contain **infinitely many elements** while a program still returns a **finite** result? The answer is **yes**, provided the program only requests an amount of data computable in finite time and the execution model supports generating elements **on demand**. For example, taking the first five natural numbers does not require constructing the entire set of natural numbers.

~~~haskell
take 5 [1..]
-- [1,2,3,4,5]
~~~

This is an important idea in **Functional Programming**: we can describe *a data source with no end point* and compose pure transformations, while **the consumer** determines how far evaluation must proceed. However, merely writing "lazy" or adding a "take" function is **not enough** for every expression on an infinite sequence to terminate. One must understand the exact dependencies between source, transformations, and the question being asked.

This lesson belongs to the **Evaluation and laziness** chapter of the **FUNCTIONAL_PROGRAMMING** module. After studying, you will be able to:

- Distinguish a **descriptively infinite sequence** from a **sequence materialized in memory**.
- Explain how **lazy evaluation**, **call-by-need**, and **iterators/generators** support taking finite prefixes.
- Determine the conditions for a consumer to terminate on an infinite sequence, including with **map**, **filter**, **takeWhile**, **fold**, **scan**, or whole-sequence operations.
- Spot cases of *failing to produce the next element*, operations requiring the entire sequence, or excessive memory retention.
- Apply this model in Haskell and multi-paradigm languages like Python/TypeScript.

## 1. What really is an "infinite sequence"?

A **finite sequence** has a definite number of elements, such as:

~~~text
[1, 2, 3, 4, 5]
~~~

An **infinite sequence** can be described by a rule for generating the next element without a final bound:

~~~text
1, 2, 3, 4, 5, 6, 7, ...
~~~

To process an infinite sequence on a machine with finite memory, we cannot pre-generate and store all elements. Instead, the program stores a **generation description** and computes the next part only on demand.

For instance, the sequence of positive odd numbers can be described as:

\[
a_n = 2n + 1,\qquad n=0,1,2,\ldots
\]

A consumer requesting the first four elements will receive **[1, 3, 5, 7]**. Subsequent elements only have the property of *being generable*; we do not need to compute them to answer this request.

Points of distinction:

| Concept | Meaning | Needs to hold entire sequence? |
| --- | --- | --- |
| **Infinite source** | Rule capable of continuing to generate elements without bound | No |
| **Finite prefix** | First n elements of a source | Only n elements if retained |
| **On-demand stream** | Each element request triggers one computation step | Not necessarily |
| **Full materialization** | Converts all elements into a complete list/array | Infeasible for infinite sequences |

Infinite sequences can appear even in systems where actual data at any moment is finite. For example, sensor event streams, access logs, or messages have a **start time with no known end time**. They are commonly modeled as unbounded streams, even though in any specific run the number of arrived events so far is always finite.

## 2. Strict evaluation and lazy evaluation

Under **strict/eager evaluation**, arguments or expressions are usually computed before calling the function that uses them. If an infinite list had to be fully constructed before slicing off five elements, the program would never reach the slice step.

Under **non-strict evaluation**, the program can defer parts not yet needed. Haskell uses **call-by-need**: a deferred expression is evaluated when needed and the result is usually **shared** to avoid recomputing the same expression.

Incremental demand model:

~~~text
consumer: "I need 3 elements"
            |
            v
source: generate 1 -> generate 2 -> generate 3 -> stop requesting
            |
            +--> 4, 5, 6, ... do not need evaluation yet
~~~

The key point is **how much must be evaluated to observe the requested result**, not how long the source declaration is.

### 2.1. Haskell and infinite sequences

In Haskell, lists can be generated and consumed on demand:

~~~haskell
take 5 [1..]
-- [1,2,3,4,5]

take 4 (repeat 7)
-- [7,7,7,7]

take 6 (cycle [1,2])
-- [1,2,1,2,1,2]

take 5 (iterate (*2) 1)
-- [1,2,4,8,16]
~~~

- **[1..]** represents the continuously increasing sequence starting from 1.
- **repeat 7** produces an infinite stream of the same value.
- **cycle [1,2]** repeats the elements of a non-empty list; **cycle []** cannot produce a valid repeating sequence and throws an error when evaluated.
- **iterate (*2) 1** produces **1, 2, 4, 8, ...** in turn, each element using the previous element's result.

We can also recursively define an infinite sequence:

~~~haskell
ones :: [Integer]
ones = 1 : ones

take 5 ones
-- [1,1,1,1,1]
~~~

The **(:)** operator constructs a list node consisting of a head element and the remainder. The remainder is a description that does not need to be expanded completely, so nodes can be built one by one when demanded by the consumer.

### 2.2. "Pure" and "lazy" are two different properties

**Purity** concerns whether results depend solely on inputs and whether observable side effects occur. **Laziness** concerns *when* expressions execute. The two properties are not identical:

- **Haskell** favors pure functions and uses non-strict evaluation.
- **Elm** favors pure functions yet evaluates predominantly strictly.
- **Python/JavaScript** are multi-paradigm; ordinary expressions are predominantly eager, though **generators/iterators** can produce data on demand.

For example, a Python generator can read a file or send network requests while being consumed. It is still **lazy in how it produces elements**, yet the operation can be **impure**. Conversely, a function adding two numbers can be **pure yet eager**.

## 3. Three conditions for finitely consuming an infinite sequence

For a pipeline consisting of a source, transformations, and a consumer, a finite result can be produced in finite time when **all** of the following conditions hold simultaneously.

### Condition 1: Source and transformations support incremental data delivery

Instead of constructing all data upfront, operations along the path to the consumer must be able to produce the needed part without traversing the entire source. Functions like **map** usually have this property; **sort** and **reverse** on general infinite sequences do not.

### Condition 2: The consumer only demands a determinable finite amount of information

The consumer may:

- request exactly **n** elements via **take n**;
- request the **k**-th element for **finite k**;
- stop upon obtaining a **finite witness**, such as finding a number matching a condition or an element violating a predicate.

If the consumer wants to **count all elements**, **sum everything**, **get the last element**, or **sort the entire** infinite sequence, it will generally never terminate.

### Condition 3: Each needed result is computed in a finite number of steps

This is an often-overlooked condition. A consumer asking for just one element can still wait forever if a filter searches for an element that **never appears**, or if computing the next element recurses infinitely.

The property that “to produce each output element, the program needs only a finite amount of work” is commonly called **productivity**.

~~~haskell
take 3 (filter even [1..])
-- [2,4,6]  -- each subsequent even number appears after finitely many steps

-- Do not run the expression below expecting a result:
-- take 1 (filter (<0) [1..])
-- There are no negative numbers in [1..], so filter never produces the first element.
~~~

You cannot conclude termination solely from the consumer being named **take**: you must examine *the path to produce every element that `take` needs*.

## 4. When transformations produce finite prefixes

Transformations like **map**, **zipWith**, and **scanl** can yield results incrementally when the per-step transformation function terminates.

### 4.1. map: element-wise transformation

~~~haskell
take 5 (map (^2) [1..])
-- [1,4,9,16,25]
~~~

To compute the first five squares, **map** only needs five numbers from the source. Each output element depends on exactly one corresponding input element.

However, if the mapped function **does not terminate** on an observed value, the transformation cannot produce that value either. Constructing the *list spine* does not mean *element values* are already computed.

### 4.2. zipWith: combining sources positionally

~~~haskell
take 5 (zipWith (+) [1..] (repeat 10))
-- [11,12,13,14,15]
~~~

To obtain the first five values, **zipWith** requests a finite amount from each source. If one source is finite, the zipped result stops when there are no more pairs to combine.

### 4.3. scanl: keeping accumulated state

~~~haskell
take 5 (scanl (+) 0 [1..])
-- [0,1,3,6,10]
~~~

Unlike **fold**, **scanl** emits both the initial value and the state after each update:

~~~text
source:            1     2     3     4     5 ...
                   |     |     |     |
scanl (+) 0:    0 -> 1 -> 3 -> 6 -> 10 -> ...
consumer:          takes the first 5 states
~~~

In this example, **take 5** needs the seed and four update steps, without needing the sum of the entire sequence. The update function must be able to compute each state on demand.

### 4.4. Generating the Fibonacci sequence via lazy recursion

~~~haskell
fibs :: [Integer]
fibs = 0 : 1 : zipWith (+) fibs (tail fibs)

take 10 fibs
-- [0,1,1,2,3,5,8,13,21,34]
~~~

Here, each new element is summed from the previous two elements. **fibs** self-references yet remains productive because it has **two explicit initial values** (0 and 1), and subsequent steps depend only on already-available elements.

Not every recursive definition produces a usable infinite sequence:

~~~haskell
bad :: [Integer]
bad = bad

-- Do not run:
-- head bad
-- The expression cannot produce its first element.
~~~

**ones** and **fibs** are structured to guarantee generating the next element; **bad** merely repeats its own incomplete computation. This is the difference between a **productive infinite sequence** and a **non-terminating computation**.

## 5. take, takeWhile, and different "stopping points"

A **count-based limit** like **take 5** has a clear requirement: stop after five elements. A **condition-based limit** like **takeWhile p** must wait until encountering the first value that makes **p** false.

~~~haskell
take 5 [1..]
-- [1,2,3,4,5]

takeWhile (<6) [1..]
-- [1,2,3,4,5]

take 4 (drop 10 [1..])
-- [11,12,13,14]
~~~

**takeWhile (<6)** terminates because after values 1 through 5, the source generates **6**, making the condition false. **take 4 (drop 10 [1..])** skips ten elements, then takes the next four; total work remains finite.

A seemingly "simple" condition does not guarantee finding a stopping point:

~~~haskell
-- Do not run this expression expecting a finite list:
-- takeWhile (>0) [1..]
-- Every element is > 0, so the result remains an infinite sequence.
~~~

That **does not mean** you cannot take part of the result above:

~~~haskell
take 5 (takeWhile (>0) [1..])
-- [1,2,3,4,5]
~~~

Because the outermost consumer only needs five elements, it does not require **takeWhile** to prove the condition will ever become false.

To detect whether an operation can stop, ask: **How many values does the consumer need? To produce those values, how many input elements must each transformation read?**

## 6. filter: a finite consumer can still wait forever

**filter** only emits elements matching a condition. Producing one output element might require skipping many input elements.

~~~haskell
take 4 (filter even [1..])
-- [2,4,6,8]

take 3 (filter (>100) [1..])
-- [101,102,103]
~~~

Both expressions above terminate because each searched element appears at a **finite position** in the source. Conversely:

~~~haskell
-- Do not run expecting output:
-- take 1 (filter (<0) [1..])
-- No element satisfies the condition.
~~~

In the last case, the consumer demands **one** result, yet filter has to read forever without ever encountering a negative number. The filter **is not productive for the first result**. Laziness cannot solve the absence of matching data.

### 6.1. Operation order changes the meaning of bounds

~~~haskell
take 3 (filter even [1..])
-- [2,4,6] -- takes 3 even numbers from the infinite source

filter even (take 3 [1..])
-- [2]     -- filters the first 3 elements of the source
~~~

**take after filter** bounds *the number of matching outputs*, yet may have to inspect very many elements. **take before filter** bounds *the number of source elements inspected*, guaranteeing no further reads past the budget, at the trade-off of possibly receiving fewer results than desired.

~~~haskell
filter (<0) (take 100 [1..])
-- []  -- examined finitely many (100) elements and knows none exist within that range
~~~

The result **[]** only means **none found in the first 100 elements**, rather than proving another source will never emit a match later. This is the difference between a **conclusion over a finite window** and a **global conclusion over an infinite sequence**.

## 7. Searching and short-circuit logic: when is there a finite witness?

Certain functions such as **any**, **all**, and **find** can terminate early upon encountering an element sufficient to conclude.

| Question | Witness enabling early stop | If no witness exists |
| --- | --- | --- |
| **any p**: does at least one element satisfy p? | One element with **p = True** | May traverse forever |
| **all p**: do all elements satisfy p? | One element with **p = False** to return **False** | May traverse forever trying to prove **True** |
| **find p**: what is the first element satisfying p? | One element satisfying p | May traverse forever if not found |
| **takeWhile p** | One element making p false ends the result list | If every element satisfies p, result is infinite |

~~~haskell
any (>100) [1..]
-- True -- encounters 101 in finitely many steps

all (<100) [1..]
-- False -- encounters 100 in finitely many steps

-- Do not run expecting a finite result:
-- all (>0) [1..]
-- Returning True requires verifying every element; cannot terminate by traversal.
~~~

**Short-circuiting** works especially well with lazy structures when the remainder of the sequence can go **undemanded**. For example:

~~~haskell
foldr (||) False (True : repeat False)
-- True
~~~

At the first step, **True || rest** is already enough to return **True**; because the second argument of **(||)** does not need evaluation, the infinite tail is not traversed. The same **foldr** will not return a result if the combining function demands the entire tail:

~~~haskell
-- Do not run expecting a result:
-- foldr (+) 0 [1..]
-- An infinite sum has no finite end point in ordinary numeric types.
~~~

Thus, the answer to "does foldr work on infinite sequences?" is **it depends on whether the folding function can return without demanding its entire trailing argument**, not on the name `foldr` alone.

## 8. Operations requiring the whole sequence generally cannot terminate

The following operations are unsuitable if demanding a **final result** on a normal infinite sequence:

~~~haskell
-- The expressions below do not return a result in finite time:
-- length [1..]
-- last [1..]
-- sum [1..] :: Integer
-- reverse [1..]
-- sort [1..]  -- if Data.List (sort) is imported
~~~

To answer **length**, the end must be reached; **last** must find the final element; **sum** needs the entire total; **reverse** needs to know the last element to produce the first. For **sort**, being sure the first element is smallest also generally requires scanning the entire source, since a smaller element could appear at any time.

Compare:

~~~haskell
sum (take 5 [1..])
-- 15

last (take 5 [1..])
-- 5

reverse (take 5 [1..])
-- [5,4,3,2,1]
~~~

In all three examples, **take** narrowed the data down to a finite list **before** the whole-sequence operation acted.

A practical rule is: **If an operation requires knowing "all", "last", or "smallest among all elements", verify whether a finite boundary has already been applied.**

## 9. Multi-paradigm languages: generators also enable finite consumption

Haskell supports lazy lists at the language-semantics level. **Python** and **JavaScript/TypeScript** usually evaluate expressions eagerly, yet provide **generators** that emit elements on demand. This brings the same *unbounded source, finite consumer* pattern into multi-paradigm languages.

### 9.1. Python: itertools.count and islice

~~~python
from itertools import count, islice

def squares():
    for n in count(1):
        yield n * n

first_five = list(islice(squares(), 5))
print(first_five)  # [1, 4, 9, 16, 25]
~~~

**count(1)** can generate unbounded natural numbers; **yield** supplies each square; **islice(..., 5)** requests only five elements. The outer **list** materializes the result, which has only five elements.

Calling **list(squares())** on an unbounded generator will keep consuming, allocating memory, and fail to complete normally.

Python generators do not guarantee purity: if a generator body reads the clock, mutates shared data, or calls an API, effects happen as the consumer pulls elements. Thus, **when side effects occur** can depend on how consumption happens.

### 9.2. TypeScript: an infinite source and bounded consumer

~~~typescript
function* naturals(): Generator<number> {
  let current = 1;
  while (true) {
    yield current;
    current++;
  }
}

function take<T>(source: Iterable<T>, count: number): T[] {
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new RangeError("count must be a non-negative safe integer");
  }

  const iterator = source[Symbol.iterator]();
  const result: T[] = [];

  try {
    for (let i = 0; i < count; i++) {
      const next = iterator.next();
      if (next.done) break;
      result.push(next.value);
    }
  } finally {
    iterator.return?.();
  }

  return result;
}

console.log(take(naturals(), 5));
// [1, 2, 3, 4, 5]
~~~

In this example:

1. **naturals()** creates a generator object. The generator body does not run infinitely upon creating the object.
2. Each time the consumer calls **iterator.next()**, the generator advances to the next **yield**.
3. **take** calls at most **count** times to collect desired elements; it does not demand generating the sixth element.
4. **iterator.return?.()** lets the iterator close if supported. This should be considered when a generator holds resources; closing can trigger **finally** blocks inside the generator.

Unlike a Haskell list that can be shared and evaluated on demand, many generators are **stateful, single-use iterators**. Once the same generator has supplied five elements, the next read usually starts at the sixth element. Create a fresh generator when reading from the beginning is needed.

Also, JavaScript's **number** only represents every integer exactly up to a safe limit. The **naturals** source above illustrates unboundedness in **generation steps in the model**, yet once past **Number.MAX_SAFE_INTEGER**, increments no longer represent every integer accurately. If an application needs exact large integers, use **bigint** and verify real resource limits.

## 10. Finite consumption does not guarantee low memory usage

**Not pre-creating the entire sequence** is often advantageous, yet does not mean every lazy pipeline uses constant memory.

Common causes:

- **Retaining a reference to the head of the sequence** while evaluating deep into the tail; earlier values can stay alive.
- **Accumulating deferred expressions** (*thunks*) without forcing intermediate numeric results in time.
- **Collecting all emitted elements** into an unbounded list/array or cache.
- **Growing per-step state**, such as repeatedly copying history into the new state.
- **Producer faster than consumer** in a pipeline with an unbounded buffer.

### 10.1. Thunks when folding finite lists

Haskell uses lazy evaluation, so **foldl** with arithmetic can build a large chain of deferred expressions if not forced appropriately. For large finite sets, **foldl'** from **Data.List** is usually the practical choice to force the accumulator state to strict enough form after each step:

~~~haskell
import Data.List (foldl')

total :: Integer
total = foldl' (+) 0 (take 1000000 [1..])
-- 500000500000
~~~

**foldl'** keeps accumulator thunks under control in this finite example, yet **does not make a fold that must traverse an infinite source terminate**:

~~~haskell
-- Do not run expecting a result:
-- foldl' (+) (0 :: Integer) [1..]
~~~

To receive **intermediate results** instead of a single final sum, look at **scanl/scanl'**. However, holding all scan results in RAM still grows memory with the number of states produced.

### 10.2. Streaming must pair with rate and resource management

In real event-processing systems, the consumer can be slower than the source. That requires **backpressure**, buffer limits, drop/catch-up policies, or external storage. Pure *pull*-based generators naturally throttle to consumer speed; *push*-based asynchronous sources require additional throttling mechanisms.

Assuming **n** requested results, with a generator and per-step transformation costing **O(1)**:

| Consumption approach | Time for n results | Memory holding results |
| --- | --- | --- |
| **take n** then store as list/array | O(n), if each result takes O(1) | O(n) |
| Iterate n elements and process immediately | O(n), if each result takes O(1) | Can be O(1) auxiliary memory |
| **filter** then take n results | Depends on how many elements must be scanned for n matches | Depends on buffering and storage |
| **sort** an entire infinite source | No general finite completion bound | Unsuitable to materialize completely |

These O(n) bounds assume **fixed-size state** and finite generation per element. If each step grows costlier, or millions of elements must be scanned for one filter match, actual runtime can be much larger.

## 11. Recursion, fold, and productivity: same syntax, different termination

When designing infinite sequences in FP, two kinds of results must be distinguished:

**Stream-shaped results**: can keep emitting elements without ending the whole process.

~~~haskell
take 5 (scanl (+) 0 [1..])
-- [0,1,3,6,10]
~~~

**Single final-value results**: typically require processing all data to answer.

~~~haskell
-- Do not run expecting a final sum:
-- foldl (+) 0 [1..]
~~~

Even **foldr** can only terminate early if the combining function does not demand the entire tail in the case at hand. Meanwhile, **scanl** can emit each state; the consumer takes responsibility for deciding how many states suffice.

This connects directly to FP concepts:

- **Pure functions** allow reasoning about each generation step solely from inputs and known state, without hidden side effects.
- **Immutable data** makes sharing prefixes and intermediate states more predictable.
- **Higher-order functions** like `map/filter/take` allow composing pipelines instead of writing one loop handling every concern at once.
- **Recursion** describes element generation rules, while requiring a recursive structure that stays productive.
- **Lazy evaluation** determines when the next part needs to be computed.
- **Functor/Monad** are abstractions for transforming and composing computations in context; by themselves they **do not guarantee** an infinite pipeline terminates. Managing I/O, errors, and side effects remains a separate concern.

Using FP style in a multi-paradigm language achieves many similar benefits via generators, immutable objects, and I/O-handling boundaries, though the author must actively guard side-effect boundaries and control iterator lifecycles.

## 12. Common misconceptions

| Claim | Accurate correction |
| --- | --- |
| "An infinite sequence must occupy infinite memory right when declared." | A lazy source/iterator can store only the generation rule and current state. |
| "Having `take n` guarantees the expression terminates." | True only if every requested element can be computed in finitely many steps. |
| "`filter` only drops elements so it cannot run forever." | `filter` can scan forever looking for a nonexistent element. |
| "`takeWhile` always returns a finite list." | If the condition never becomes false, the result can remain infinite. |
| "Lazy means the program does not perform the computation." | Computation is **deferred** until needed, not deleted. |
| "JavaScript/Python generators are always pure." | Generators can still perform I/O, mutate state, or read the clock. |
| "Lazy saves memory by default." | Caches, thunks, retaining sequence heads, and buffers can raise memory usage significantly. |
| "`foldr` can always handle infinite sequences." | Only certain combining functions can return without evaluating the whole tail. |
| "Having generated five elements guarantees every later element can be generated." | A later step can still fail to terminate or throw an error. |

## 13. Practice: determining which expressions terminate

### Exercise 1 — Classification

Assume arithmetic operations on observed elements terminate. State which expressions return a finite result and which do not:

~~~haskell
-- A
take 4 (map (*3) [1..])

-- B
take 2 (filter (>1000) [1..])

-- C
take 2 (filter (<0) [1..])

-- D
sum (take 4 [1..])

-- E
last [1..]

-- F
any (==7) [1..]

-- G
all (>0) [1..]
~~~

**Solutions:**

| Expression | Terminates? | Result / Reason |
| --- | --- | --- |
| A | Yes | **[3,6,9,12]** |
| B | Yes | **[1001,1002]**; must scan over 1,000 elements, still finite |
| C | No | No negative numbers in **[1..]** |
| D | Yes | **10**; bounded source to four elements |
| E | No | Sequence has no last element |
| F | Yes | **True**; finds 7 |
| G | No | Proving all elements positive by traversal requires checking forever |

### Exercise 2 — Reordering operations

Evaluate and explain the difference:

~~~haskell
take 3 (filter odd [1..])
filter odd (take 3 [1..])
~~~

**Solution:** results are **[1,3,5]** and **[1,3]** respectively. The first expression takes three odd numbers; the second only inspects the first three source elements.

### Exercise 3 — Scan on an infinite source

Given **scanl (+) 0 [1..]**. Why does **take 6** return a result? What is the result, and how many numbers were consumed from the source?

**Solution:** **[0,1,3,6,10,15]**. There is one seed state **0** and five update states; hence only **five input elements** (`1, 2, 3, 4, 5`) are needed.

### Exercise 4 — Fixing a non-terminating pipeline

The following pipeline wants to check whether there is a negative number in **the first 100 positive natural numbers**:

~~~haskell
-- Do not run:
-- any (<0) [1..]
~~~

**Solution:** bound the range before searching:

~~~haskell
any (<0) (take 100 [1..])
-- False
~~~

This is a conclusion **within the 100-element range**, auditable and with clear completion time. To conclude for all positive natural numbers, use **mathematical reasoning** on the sequence definition instead of attempting infinite traversal.

### Exercise 5 — Designing a budgeted consumer

An application reads an event stream with no end date. It wants to raise an alert if a negative value occurs, yet report status **"not seen yet"** after at most 10,000 events. Describe how to implement it.

**Hint:** use a consumer inspecting at most 10,000 events, stopping early if a negative value appears; once the budget is exhausted, return **"not found in the 10,000 inspected events"**. Do not interpret this status as **"guaranteed no negative event will ever occur"**. In asynchronous environments, consider adding **timeouts**, task cancellation, and backpressure to bound actual waiting time.

## 14. Checklist for applying to software design

Before wiring a pipeline to an infinite or open-ended source, ask yourself:

1. **How does the source generate?** Does it truly generate elements on demand, or materialize upfront before the consumer receives it?
2. **How many inputs must be read per output element?** Could it scan forever without finding a match?
3. **What is the consumer's stopping point?** Count, time, logical witness, or end-of-stream?
4. **Which operations require the whole sequence?** Are there `reverse`, `sort`, `length`, `last`, a final-sum `fold`, or equivalent aggregation before a bound?
5. **Where will memory be retained?** Are head references, caches, thunks, scan histories, and queues bounded?
6. **Where do effects live?** If a generator reads data or calls APIs, what do early stopping, reruns, and error handling mean?
7. **Is the result stated with accurate scope?** "Absent from the first 100 elements" differs from "does not exist in the entire sequence."

An infinite sequence **is not magic creating infinite data in RAM**: it is a description expandable step by step. A program terminates when **consumer demand is finite** and **every needed piece can be computed in finitely many steps**. Understanding both conditions allows combining laziness, pure functions, recursion, and data transformations safely, reasoningly, and measurably.
