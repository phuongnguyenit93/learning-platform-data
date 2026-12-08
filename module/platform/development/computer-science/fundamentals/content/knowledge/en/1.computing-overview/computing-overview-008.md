# How to Learn with Models, Examples, Counterexamples, Experiments, and Result Explanations

> **Chapter:** Overview of the Discipline  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — computer science foundations from computational thinking, information representation, logic, algorithms, data structures, and complexity to how programs operate on operating systems, networks, databases, and in real-world problems.

A computer science learner needs not only to know *what output a program produces*, but also to explain *why*, *when the result remains valid*, and *what evidence supports that conclusion*. An effective learning method continually links five activities: **build a model → test with examples → seek counterexamples → design experiments → explain and refine the model**.

After this lesson, you will be able to:

1. Turn a vague technical claim into a model with assumptions, inputs, and testable predictions.
2. Select representative examples, boundary cases, and counterexamples to check understanding.
3. Design simple experiments while keeping compared factors equivalent.
4. Distinguish observed results, result explanations, and claims not yet established.
5. Apply this workflow when studying data representation, algorithms, complexity, operating systems, networks, and databases.

## 1. Starting from a Testable Question

Consider the statement: "Binary search is faster than linear search." It sounds reasonable, yet it omits much: is the list sorted, how is "fast" measured, how large is the data, and must sorting cost be paid?

A more useful statement is:

> For a **sorted** sequence, counting each element check as one inspection, when searching for a value **absent from the sequence**, linear search's inspection count grows proportionally with sequence length, whereas binary search grows much more slowly as sequence size increases.

The refined claim has a **subject**, **conditions**, a **metric**, and a **prediction**. We can write code to test it, search for cases where it fails, and compare observations with theory.

A learning cycle can iterate many times:

~~~text
Question
   ↓
Model + assumptions
   ↓
Refutable prediction
   ↓
Examples + counterexamples + experiment
   ↓
Observation and explanation
   ↓
Keep, narrow, or revise model → ask next question
~~~

Crucially, **do not confuse the model with the system itself**: a model deliberately omits details so we can understand one aspect of the system.

## 2. Learning with Models: Choosing What to Keep

### 2.1. What Comprises a Model?

In computer science, a model is a selective representation of a system or problem. It may be a diagram, logical rules, a data structure, pseudocode, a cost formula, or a simulation program. A good model need not match reality in every detail; it must be **accurate enough for the question at hand**.

When encountering a new concept, write down five parts:

| Part | Question to Answer | Example: Binary Search |
|---|---|---|
| Input | What does the system receive? | A numeric sequence and a target value |
| Assumptions | What must hold beforehand? | The sequence is sorted in ascending order |
| Rules | How does the system transform state? | Compare middle element, discard half of search range |
| Output | How is the result defined? | A valid index or −1 if not found |
| Scope | What does the model omit or not guarantee? | Sorting cost, CPU caches, actual wall-clock runtime |

Without assumptions, you may apply a valid algorithm to unsuitable data. Without a defined output, it is hard to tell if an example is "right." Without scope, you easily overgeneralize an in-model conclusion into an exaggerated claim about reality.

### 2.2. From Operations to Predictions

Linear search inspects elements one by one. If the target does not appear in a sequence of *n* elements, it inspects **n** elements.

Binary search on an ascending sequence compares the target with the middle element. If the target is greater than the middle element, the left half cannot contain it; if smaller, the right half cannot contain it. After each step, roughly half the search range remains. After *k* steps, remaining size is roughly *n / 2^k*. That is why steps grow with **log₂(n)** rather than linearly with *n*.

This is an **inspection-count cost model**. It is useful for learning algorithmic complexity, yet it does not predict the exact milliseconds a program takes. On a real machine there are function call costs, memory accesses, branch prediction, interpreter overhead, OS load, and many other factors.

### 2.3. Each Question Needs an Appropriate Abstraction Level

| What You Want to Understand | Appropriate Model | Temporarily Ignored Details |
|---|---|---|
| How is information stored? | Bits, bytes, encodings, number representations | Physical circuitry of memory cells |
| Is the algorithm correct? | State, preconditions, loop invariants | Latency of individual CPU instructions |
| How does algorithm cost scale? | Operation counts vs. input size | Timing noise on one machine |
| How do concurrent programs behave? | Processes/threads, execution schedules, shared regions | Individual CPU cycles |
| How long does network transfer take? | Latency, bandwidth, payload size | Hardware specifics of each network device |
| Why is a database query slow? | Rows scanned, indexes, execution plan | Exact placement of every block on disk |

**Model selection principle:** start with the simplest model that answers the question, state assumptions explicitly, and add detail only when observations diverge from predictions.

## 3. Learning with Examples: Checking Normal and Boundary Cases

Examples turn abstract rules into concrete sequences of steps. However, one "happy" example rarely confirms you understand a rule.

Given sorted sequence **[1, 3, 5, 7, 9]**, search for **7** with binary search:

1. Initial range is indexes 0–4; middle element at index 2 is 5.
2. Since 7 > 5, keep range 3–4.
3. Middle element of the new range at index 3 is 7; return index 3.

We checked only two elements, yet we should not conclude "it always takes two steps." Test more input types:

| Test Case | Illustrative Input | What to Observe |
|---|---|---|
| Normal | [1, 3, 5, 7, 9], find 7 | Finds a valid index |
| Absent | [1, 3, 5, 7, 9], find 4 | Returns −1 after exhausting the range |
| Empty | [], find 3 | Returns −1 without indexing elements |
| Single element | [5], find 5 or 2 | Correct result in both scenarios |
| Boundary values | [1, 3, 5, 7, 9], find 1 or 9 | Does not miss first or last element |
| Duplicates | [1, 3, 3, 3, 9], find 3 | Returns **one** index holding 3; not guaranteed to be the first |
| Violated assumption | [9, 1, 7, 3, 5], find 9 | Algorithm correctness is no longer guaranteed |

Test cases serve different purposes. **Normal examples** illustrate the mechanism. **Boundary cases** verify edge behavior like empty or single-element sequences. **Invalid inputs** reveal preconditions. **Adversarial inputs** intentionally stress the algorithm to expose bugs or weaknesses.

When self-studying, do not merely run provided examples. **Predict the result before running**, write down your reason, then examine discrepancies between prediction and observation. Discrepancies typically pinpoint gaps in understanding.

## 4. Learning with Counterexamples: Refuting Overbroad Claims

A **counterexample** is a concrete case showing a general statement fails within its claimed scope. One valid counterexample suffices to refute an "always" claim, though it does not prove a new rule holds in all cases.

Take **[9, 1, 7, 3, 5]** and search for **9**:

- Step 1: check middle element 7; since 9 > 7, discard indexes 0–2.
- Step 2: check index 3, which is 3; continue right.
- Step 3: check index 4, which is 5; continue right and conclude not found.
- Meanwhile, 9 actually sits at index 0.

This case **refutes** the claim "binary search finds correctly on any sequence." It **does not refute** the properly scoped claim: "binary search works correctly on sequences sorted under the same comparison order."

Common reasoning traps:

| Overbroad Claim | Counterexample or Limit | Revised Claim |
|---|---|---|
| “Binary search is always faster than linear.” | Very small arrays; preparation/sorting cost can outweigh benefits | Compare under identical conditions and metrics; include prep costs |
| “One character always takes one byte.” | Letter “á” in UTF-8 usually takes 2 bytes; many emojis take 4 bytes | Distinguish characters, Unicode code points, and bytes in an encoding |
| “Two threads always print in launch order.” | The OS can schedule threads in different orders | Order is guaranteed only with proper synchronization |
| “Having an index makes every DB query faster.” | Small tables or queries reading most rows may favor a table scan | Inspect execution plan, selectivity, and access costs |

A systematic way to generate counterexamples is asking: "What if input is empty?", "What if all elements are equal?", "What if order is reversed?", "What if data is 1,000x larger?", "What if two operations run concurrently?", "What if an unstated assumption stops holding?".

**Distinguish bugs from invalid preconditions:** if an algorithm is specified to accept only sorted sequences, an unsorted input illustrates why the precondition is needed; it is not evidence the algorithm fails on valid inputs.

## 5. Learning with Experiments: Producing Reproducible Evidence

### 5.1. Designing a Small Experiment

Let us test the prediction: "When element count doubles and the target is absent, binary search's inspections increase by roughly one, while linear search inspects proportionally more elements."

Experiment design:

- **Independent variable:** sequence size *n* (8, 16, 32, 64).
- **Measured variable:** how many times the algorithm **inspects an element**; this is not total machine comparisons.
- **Controlled factors:** sequences are ascending integers from 0 to *n − 1*; target equals *n* so it is guaranteed absent; identical definition of one inspection.
- **Hypothesis:** linear search inspects exactly *n* elements; binary search grows much more slowly in inspections.

Run the Python 3 code below. Both functions return a tuple **(index, inspection_count)**; index −1 means not found.

~~~python
def linear_search(items, target):
    inspections = 0
    for index, value in enumerate(items):
        inspections += 1
        if value == target:
            return index, inspections
    return -1, inspections


def binary_search(items, target):
    # Precondition: items is sorted in ascending order.
    left, right = 0, len(items) - 1
    inspections = 0
    while left <= right:
        middle = (left + right) // 2
        inspections += 1
        if items[middle] == target:
            return middle, inspections
        if items[middle] < target:
            left = middle + 1
        else:
            right = middle - 1
    return -1, inspections


print("n | tuyen_tinh | nhi_phan")
for n in (8, 16, 32, 64):
    items = list(range(n))
    target = n  # Not in items.
    linear_count = linear_search(items, target)[1]
    binary_count = binary_search(items, target)[1]
    print(n, linear_count, binary_count, sep=" | ")
~~~

Expected output:

~~~text
n | tuyen_tinh | nhi_phan
8 | 8 | 4
16 | 16 | 5
32 | 32 | 6
64 | 64 | 7
~~~

This is a **deterministic step-counting** experiment: for the exact data and algorithms above, results do not depend on CPU speed. You can trace every step by hand. As *n* grows from 8 to 64, linear search inspections rise from 8 to 64, while binary search rises from 4 to 7. The observed pattern aligns with O(n) and O(log n) analysis for this case.

Note that **O(...)** notation describes growth bounds with input size under a cost model, not a formula predicting milliseconds of execution. From the table above, we **must not** conclude binary search is "exactly 64/7 times faster" on every machine: we measured only element inspections, and only one scenario type.

### 5.2. Intentionally Breaking an Assumption

Once the valid experiment matches predictions, try unsorted data:

~~~python
items = [9, 1, 7, 3, 5]
print(linear_search(items, 9))  # (0, 1)
print(binary_search(items, 9))  # (-1, 3)
~~~

This observation is not a random glitch. It aligns with the **mechanism**: discarding half the sequence is valid only when elements are ordered. Breaking the precondition breaks the chain of reasoning guaranteeing correctness.

### 5.3. When Should You Measure Wall-Clock Time?

Step counting aids learning algorithms; timing helps evaluate programs on concrete devices and datasets. When moving to wall-clock timing:

1. Define precisely **what work is measured**: lookup only, or also data creation and sorting?
2. Use inputs of equivalent meaning and difficulty; verify functions return right answers before timing.
3. Run multiple trials, record distributions, and summarize with metrics like median; do not rely on a single stopwatch run.
4. Control or record background apps, CPU load, caches, language versions, and hardware configuration.
5. State the scope of applicability: timings on one machine, size, and data shape **do not automatically** hold for all environments.

If searching for one value in a new dataset **only once**, sorting before binary search may not pay off. If performing **many lookups** on sorted data, the trade-off shifts. Engineering choices must therefore account for preparation costs, update costs, and query volume.

## 6. Learning by Explaining: From Observation to Mechanism

A good experiment report answers at least four questions:

1. **Observation:** what exactly was measured or seen? Example: with 64 elements and an absent target, linear inspected 64 elements and binary inspected 7.
2. **Mechanism:** why is there a difference? Linear search eliminates few candidates per step; binary search eliminates roughly half thanks to order.
3. **Scope limits:** under what conditions does the result apply? These two Python functions, ascending sequences, absent targets, measured by inspection count.
4. **Next prediction:** what happens at 128 elements? Predict 128 inspections for linear and 8 for binary under this data setup; verify by adding 128 to the loop.

Do not conflate these three levels:

| Level | Example | Do Not Immediately Infer |
|---|---|---|
| **Observed data** | Program reports 7 inspections at n = 64 | “Every input takes 7 inspections” |
| **Model explanation** | Narrows search range by about half each step | “Wall-clock runtime drops by that exact ratio” |
| **General conclusion** | Worst case on sorted arrays grows as O(log n) | “Binary is always the best choice for all data” |

When observations disagree with predictions, check in order: (a) does code match the intended algorithm; (b) do inputs satisfy preconditions; (c) are measurement units consistent; (d) were unmodeled factors present; (e) was the initial hypothesis too broad? **Never tweak an explanation just to fit one number**; identify the mechanism and test with a fresh experiment.

A "no significant difference" result is also valuable. Two methods may be nearly equivalent at small sizes, measurement noise may mask differences, or the hypothesis may need revision. Report results that contradict expectations rather than cherry-picking trials supporting a prediction.

## 7. Connecting the Method to CS Fundamentals Topics

These five activities are not restricted to algorithms. They help formulate better questions across almost every topic in COMPUTER_SCIENCE_FUNDAMENTALS.

### 7.1. Information Representation: "One Character Equals One Byte?"

**Over-simplified model:** every displayed character costs one byte.  
**Better model:** a byte is an 8-bit storage unit; a string must be encoded under a rule like UTF-8, and byte count depends on Unicode code points as well as string representation.

Python 3 example:

~~~python
for text in ("A", "á", "🙂"):
    print(text, len(text), len(text.encode("utf-8")))
~~~

Results are **1, 2, and 4 UTF-8 bytes**, even though each string in this example has one Unicode code point as Python counts length. Visually *identical* characters can also be encoded with multiple code points, such as precomposed "á" vs. "a" plus combining acute accent. Therefore, separate three concepts: **perceived character**, **Unicode code point**, and **encoded byte count**.

The **counterexample** here does not make UTF-8 "inconsistent"; it refutes the false assumption that displayed characters, code points, and bytes always correspond one-to-one. The check is encoding varied cases and comparing the proper units.

### 7.2. Logic and Correctness: Testing Does Not Replace Proof

Suppose a search function returns index *i* when *x* is found. We need a clear postcondition: if returning a non-negative index, that index must be within bounds and its element must equal *x*; if returning −1, *x* must not appear in a **valid** sequence.

Passing several examples uncovers bugs, yet does not prove a function works for all inputs. To raise confidence, combine:

- **Precondition:** sequence sorted ascending.
- **Loop invariant:** if *x* exists and has not been found yet, it remains within index range *left* to *right*.
- **Progress:** each iteration shrinks the search range.
- **Termination:** when the range is empty, no valid index holds *x*; when the middle element equals *x*, return the matching index.

This reasoning connects the logical model to executable code. Without an invariant or justification that halving the range is safe, a few passing runs cannot establish general correctness.

### 7.3. Data Structures and Complexity: Asking "Under What Conditions?"

Lists, sets, hash tables, and search trees suit different operations. For example, element lookup in a hash-based structure often has near-O(1) expected cost under assumptions about hash distribution and implementation; yet collisions, hash computation cost, memory, and data traits can impact performance.

When reading a complexity comparison table, ask: which operation is considered, average or worst case, how much memory is required, and is building the structure costly? A useful counterexample is a structure "faster" for lookups yet slower under frequent updates or rebuilds.

### 7.4. Operating Systems: Sequential Models vs. Concurrent Execution

Single-threaded programs are easy to model as a command sequence. With multiple threads/processes, schedules can interleave; the same unsynchronized code can yield different outcomes across runs. Build a table of read/write steps on shared variables, trace possible interleavings, and find a counterexample to "the thread launched first always finishes first."

If two threads both execute "read current value, then write value plus one," the final result can miss an increment when both read the same initial value without synchronization. An execution-schedule model explains the mechanism far better than rerunning the program hoping to reproduce the bug.

### 7.5. Computer Networks: Separating Latency and Throughput

An initial model for data-transfer time might be **time ≈ initial latency + data size / effective transfer rate**. This predicts larger payloads take longer to transfer, while high-latency links remain slow even when exchanging many small messages.

Test a counterexample to "high-bandwidth networks make every request finish fast": a tiny request can still be slow due to round-trip latency, connection setup, server processing, queuing, or packet retransmissions. Experiments must keep request sizes equivalent, separate client time from server time, and record network conditions. Simple models are useful, yet must expand when these factors appear.

### 7.6. Databases: Indexes Are Hypotheses to Measure

The hypothesis "adding an index makes queries faster" must be narrowed by query type and data. Formulate a question like: "On a large table, does a query filtering very few rows by an indexed column reduce rows read?"

Illustrative example: compare the execution plan of a query filtering a rare value before and after creating an index; keep data and query equivalent; observe rows/blocks read and actual time. Then test a query returning most rows: the engine may choose a full table scan because using the index is no longer beneficial. This turns "indexes are good" into understanding with **conditions and trade-offs**.

## 8. A Learning Template Usable for Any Lesson

Create a short note page for each concept using this template:

| Note Section | Required Content |
|---|---|
| Question | One concrete problem, not overly broad |
| Model | Inputs, outputs, assumptions, operating rules |
| Prediction | An observable/measurable outcome before running |
| Examples | One normal case and at least one boundary case |
| Counterexample | A case refuting an overbroad claim or clarifying preconditions |
| Experiment | Varied variable, measured variable, controlled factors, reproducibility steps |
| Results | Actual data, including values contradicting predictions |
| Explanation | Mechanism, limits, follow-up questions, and model adjustments |

### Distinguishing Types of Evidence

- **Passing example:** shows the idea works in the tested case, aiding operational understanding.
- **Valid counterexample:** sufficient to refute a "holds for all cases" claim.
- **Reproducible experiment:** gives empirical evidence under controlled conditions, supporting performance and behavior evaluation.
- **Reasoning/proof:** can guarantee a property for an entire class of inputs meeting assumptions, provided reasoning steps are valid.
- **Real-system measurement:** needed to evaluate factors abstracted away by models; should not replace correctness verification.

A helpful habit is writing two sentences after results: **"The data shows…"** and **"This aligns with mechanism… under conditions…"**. Then add **"We cannot yet conclude…"** to avoid overclaiming.

## 9. Self-Practice: Predict First, Explain After

**Exercise 1 — Boundary case.** Given an empty sequence and the binary search function in Section 5, what is the output? How many times does the loop run? Why does no out-of-bounds error occur?

**Exercise 2 — Counterexample or algorithm bug?** Someone runs binary search on `[4, 1, 8, 2]`, gets −1 searching for 4, and concludes "binary search is wrong." What condition is missing from their argument? Revise the claim.

**Exercise 3 — Experiment design.** You want to know whether binary search saves time for an app frequently looking up customers. Name at least three variables/factors to record besides element count.

**Exercise 4 — Explaining results.** Two algorithms have very different inspection counts, yet measured runtime is nearly equal on a 16-element array. Does this contradict the O(n) and O(log n) models? Give at least two possible reasons.

**Exercise 5 — Transferring domains.** An SQL query runs fast on a 100-row table, yet slow on a 10-million-row table. Write one testable hypothesis, one measurement, and one factor to keep equivalent.

### Self-Check Hints

1. Returns **(−1, 0)**; initially *left = 0* and *right = −1*, so the loop condition is false right away.
2. The sequence is unsorted; the accurate claim is that the algorithm is guaranteed only on inputs meeting the sorting precondition.
3. Lookup frequency, whether data is already sorted, insertion/deletion frequency, preparation cost, hit/miss target distribution, machine specs, and measurement method.
4. No contradiction: Big-O describes growth trends as size increases, whereas small inputs are easily dominated by fixed overhead, caches, or timing noise.
5. Example hypothesis: when filter conditions return very few rows, an index on the filtered column reduces read work on a large table; measure execution plan and rows/blocks read, keeping data, query, and environment consistent.

## 10. Quality Checklist for a Technical Conclusion

Before assuming you have mastered a topic, ask yourself:

- [ ] I can describe the concept with a concise model containing inputs, outputs, and assumptions.
- [ ] I can step through a normal example myself without looking at the answer.
- [ ] I have tested empty inputs, boundary cases, or adversarial cases suited to the topic.
- [ ] I know a counterexample refuting an **overbroad claim** without distorting the conditions of the accurate statement.
- [ ] I can name the measured variable, varied variable, and controlled factors in an experiment.
- [ ] I distinguish algorithm correctness, asymptotic complexity, and actual wall-clock runtime.
- [ ] I explain results via mechanisms while pointing out what remains unproven.
- [ ] I know how to revise a model or design a follow-up experiment when encountering unexpected data.

**Core idea:** learning computer science is practicing the ability to build conditional models, derive predictions from them, gather testable evidence, and use outcomes to refine understanding. That skill stays with you from exercises on bits and algorithms all the way to analyzing programs running on operating systems, across networks, and accessing real-world databases.
