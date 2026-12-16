# Implementing a Small SDF Network and Checking Token Balance

> **Project Goal:** Build and verify a Synchronous Dataflow (SDF) network with a feedback cycle. You will declare actors, production/consumption rates, solve balance equations to find the repetition vector, determine initial tokens to start the cycle, simulate a valid firing schedule, and prove that the marking is restored after one cycle. The project emphasizes the difference between algebraic balance, schedule executability, and actual buffer bounds.

This hands-on exercise belongs to the **Hands-on Projects** chapter of the **DATAFLOW_PROGRAMMING** module. The module studies how to represent dependencies using graphs, compose pipelines, schedule, apply backpressure, and handle distributed processing. SDF is a dataflow model in which each actor firing consumes and produces a fixed number of tokens on each port. Because rates are fixed, consistency and the repetition vector can be analyzed before running the network.

## 1. Context and Requirements

A signal processing system has three actors running in a loop:

- **A – Batch Producer:** takes two tokens from the feedback FIFO, transforms them, and emits two tokens to B.
- **B – Normalizer:** consumes one token from A, normalizes it, and emits one token to C.
- **C – Feedback Aggregator:** consumes one token from B, updates loop state, and emits one token back to A.

Edge C → A is a feedback edge. Initially, this edge holds two tokens, representing the loop's initial state. One complete cycle consists of one firing of A, two firings of B, and two firings of C.

~~~mermaid
flowchart LR
    A["A: Batch Producer"] -->|"eAB: 2 produced / 1 consumed"| B["B: Normalizer"]
    B -->|"eBC: 1 produced / 1 consumed"| C["C: Feedback Aggregator"]
    C -->|"eCA: 1 produced / 2 consumed; 2 initial tokens"| A
~~~

The project must fulfill the following requirements:

1. Declare the graph and the rate of each edge.
2. Write token balance equations for every edge.
3. Find the minimal positive integer (primitive) repetition vector.
4. Determine the initial marking so the cycle can start.
5. Propose an executable firing schedule.
6. Simulate the token count in each FIFO after every firing.
7. Verify that the firing counts in the schedule match the repetition vector.
8. Verify that the final marking at the end of the cycle equals the initial marking.
9. Compute peak token counts to derive the minimum FIFO capacity for the chosen schedule.
10. Create error scenarios to demonstrate that the checker detects invalid networks or schedules.

## 2. What Is SDF in This Project?

Synchronous Dataflow describes a network of actors communicating via FIFO tokens. Each actor has input/output ports and fixed rates per firing.

A firing of an actor:
- Can only execute when every input FIFO has at least the required number of tokens to consume.
- Consumes the exact number of tokens declared on each input edge.
- Performs the actor's computation.
- Produces the exact number of tokens declared on each output edge.

Rates do not vary with token values during a firing. This is what allows SDF to be statically analyzed before execution.

### 2.1. Terminology Used in the Project

| Term | Meaning |
| --- | --- |
| Actor | A computation or task in the graph |
| Firing | A single execution of an actor |
| Token | Unit of data transferred along an edge |
| FIFO edge | Directed token queue between two actors |
| Production rate | Number of tokens an actor emits on an edge per firing |
| Consumption rate | Number of tokens an actor takes from an edge per firing |
| Marking | Current number of tokens on each edge |
| Initial marking | Number of tokens present before the first firing |
| Repetition vector | Number of times each actor must fire in one balanced cycle |
| Schedule | Specific ordering of firings |
| Deadlock | No actor in the schedule can fire even though work is unfinished |

### 2.2. Scope of Assumptions

To keep the checker small and understandable, the project assumes:
- Every edge is a directed FIFO.
- Every actor has fixed rates.
- A firing consumes inputs first and then emits outputs.
- Token counts are non-negative integers.
- No concurrent firings in the reference simulation; the schedule is checked sequentially.
- Actors do not create or destroy tokens outside declared rates.
- The network uses a primitive repetition vector for one cycle.

A real runtime may run multiple actors in parallel if dependencies and buffers permit. The sequential schedule here is a tool to prove a cycle is executable, not a requirement that the runtime run sequentially.

## 3. Declaring Actors and Edges

The graph has three actors:

| Actor | Role | Input per firing | Output per firing |
| --- | --- | --- | --- |
| A | Batch Producer | 2 tokens from eCA | 2 tokens to eAB |
| B | Normalizer | 1 token from eAB | 1 token to eBC |
| C | Feedback Aggregator | 1 token from eBC | 1 token to eCA |

Three FIFO edges:

| Edge | Producer | Production rate | Consumer | Consumption rate | Initial tokens |
| --- | --- | ---: | --- | ---: | ---: |
| eAB | A | 2 | B | 1 | 0 |
| eBC | B | 1 | C | 1 | 0 |
| eCA | C | 1 | A | 2 | 2 |

Rates are counted per actor firing. For example, A emits two tokens on eAB each time A fires; B takes one token from eAB each time B fires.

### 3.1. Graph and Token Direction

Edges are directed from producer to consumer. The feedback edge eCA is still a normal edge regarding balance; the difference is that it carries initial tokens.

Initial tokens on the feedback edge are not data created by a firing in the current cycle. They are the starting marking so actor A has enough inputs to begin the loop.

## 4. Writing Token Balance Equations

An SDF network is balanced when the total number of tokens an actor produces on an edge in one cycle equals the total number of tokens the consumer takes from that edge.

For edge e connecting actor u to actor v:

\[
p_e q_u = c_e q_v
\]

Where:
- p_e is the producer's production rate on the edge.
- c_e is the consumer's consumption rate on the edge.
- q_u is the producer's firing count in one cycle.
- q_v is the consumer's firing count in one cycle.

Applying to each edge:

**Edge eAB:**

\[
2q_A = 1q_B
\]

**Edge eBC:**

\[
1q_B = 1q_C
\]

**Edge eCA:**

\[
1q_C = 2q_A
\]

Therefore:

\[
q_B = 2q_A,\quad q_C = q_B = 2q_A
\]

Choosing q_A = 1 to obtain the smallest positive integer vector:

\[
\boxed{q = (q_A,q_B,q_C) = (1,2,2)}
\]

### 4.1. Checking Each Edge

| Edge | Tokens produced in cycle | Tokens consumed in cycle | Balanced |
| --- | ---: | ---: | --- |
| eAB | 1 × 2 = 2 | 2 × 1 = 2 | PASS |
| eBC | 2 × 1 = 2 | 2 × 1 = 2 | PASS |
| eCA | 2 × 1 = 2 | 1 × 2 = 2 | PASS |

The repetition vector tells us the number of firings needed in one balanced cycle. It does not yet tell us which schedule is executable from the initial marking. We must check token availability separately.

## 5. Why Are Two Initial Tokens Needed on the Feedback Edge?

Actor A needs to consume two tokens from eCA. If the initial marking of eCA is 0 or 1, A cannot fire yet.

Initially:

| Edge | Initial tokens |
| --- | ---: |
| eAB | 0 |
| eBC | 0 |
| eCA | 2 |

Because eCA has two tokens, A is allowed to fire first. A consumes those two tokens and emits two tokens onto eAB. B can fire once; then C has one token to consume and emits one token back to eCA. The B → C sequence repeats once more to restore two tokens for A.

Initial tokens on the feedback edge serve as the loop's initial delay/state. If omitted, the balance equations still hold, but no schedule can start from an empty marking.

### 5.1. Algebraic Balance Does Not Automatically Prove Deadlock Freedom

A positive repetition vector indicates that production and consumption match after one cycle. It does not replace checking:
- Does the initial marking have enough tokens to start?
- Does any firing schedule exist without underflow?
- Is there an actor needing tokens that no actor can produce?
- Do FIFOs have enough capacity for the chosen schedule?

That is why the project needs both a balance checker and a schedule simulator.

## 6. Constructing a Valid Firing Schedule

With the given initial marking, choose the schedule:

\[
A \rightarrow B \rightarrow C \rightarrow B \rightarrow C
\]

Firing counts:
- A: 1 time.
- B: 2 times.
- C: 2 times.

This schedule matches the repetition vector (1, 2, 2).

### 6.1. Tracking the Marking Step by Step

Denote the marking as (eAB, eBC, eCA).

| Step | Firing | Tokens before firing | Tokens after firing | Explanation |
| ---: | --- | --- | --- | --- |
| 0 | — | — | (0, 0, 2) | Initial marking |
| 1 | A | (0, 0, 2) | (2, 0, 0) | A takes 2 from eCA, emits 2 onto eAB |
| 2 | B | (2, 0, 0) | (1, 1, 0) | B takes 1 from eAB, emits 1 onto eBC |
| 3 | C | (1, 1, 0) | (1, 0, 1) | C takes 1 from eBC, emits 1 onto eCA |
| 4 | B | (1, 0, 1) | (0, 1, 1) | B takes the remaining token from eAB |
| 5 | C | (0, 1, 1) | (0, 0, 2) | C completes the feedback loop |

The final marking equals the initial marking:

\[
M_{final} = (0,0,2) = M_{initial}
\]

This is proof that one schedule cycle completes and returns the token counts on every edge to the initial state.

### 6.2. Peak Token Count

In the chosen schedule:
- eAB reaches a maximum of 2 tokens right after A fires.
- eBC reaches a maximum of 1 token after B fires.
- eCA never exceeds 2 tokens.

Therefore, the minimum FIFO capacity sufficient for this sequential schedule is:

| Edge | Peak tokens | Minimum capacity for schedule |
| --- | ---: | ---: |
| eAB | 2 | 2 |
| eBC | 1 | 1 |
| eCA | 2 | 2 |

This is the capacity needed for the sequential reference schedule. When a runtime allows parallel firings or producers to run ahead of consumers, peak occupancy can be larger. You must simulate or analyze the actual execution schedule accordingly.

## 7. Condition for a Firing to Be Permitted

Before an actor fires, the checker must verify every input edge has enough tokens.

For actor v and input edge e:

\[
tokens(e) \ge c_e
\]

If an input lacks sufficient tokens, the firing is invalid. Token counts must never go negative and inputs must never be silently skipped.

Procedure to simulate one firing:
1. Identify all edges entering the actor.
2. Check the token count on each edge.
3. If any input lacks tokens, reject the firing.
4. Subtract the consumption rate from all input edges.
5. Add the production rate to all output edges.
6. Update peak occupancy.
7. Record the marking for audit/debug purposes.

Checking all inputs before modifying the marking prevents partially updated state when another input lacks tokens.

## 8. Implementing the Checker in Java

Use Java 17 or higher for records. Each edge stores its name, producer, production rate, consumer, consumption rate, and initial token count.

~~~java
import java.util.*;

public class SdfBalanceCheck {

    record Edge(
        String name,
        String source,
        int productionRate,
        String target,
        int consumptionRate,
        int initialTokens
    ) {}

    static boolean isBalanced(
        List<Edge> edges,
        Map<String, Integer> repetitions
    ) {
        for (Edge edge : edges) {
            int produced =
                repetitions.get(edge.source()) * edge.productionRate();

            int consumed =
                repetitions.get(edge.target()) * edge.consumptionRate();

            if (produced != consumed) {
                return false;
            }
        }
        return true;
    }

    static void fire(
        String actor,
        List<Edge> edges,
        Map<String, Integer> tokens
    ) {
        // Check every input before changing any marking.
        for (Edge edge : edges) {
            if (edge.target().equals(actor)
                    && tokens.get(edge.name()) < edge.consumptionRate()) {
                throw new IllegalStateException(
                    "Not enough tokens on " + edge.name()
                    + " before actor " + actor
                );
            }
        }

        // Consume input tokens.
        for (Edge edge : edges) {
            if (edge.target().equals(actor)) {
                tokens.put(
                    edge.name(),
                    tokens.get(edge.name()) - edge.consumptionRate()
                );
            }
        }

        // Produce output tokens.
        for (Edge edge : edges) {
            if (edge.source().equals(actor)) {
                tokens.put(
                    edge.name(),
                    tokens.get(edge.name()) + edge.productionRate()
                );
            }
        }
    }

    static int gcd(int a, int b) {
        while (b != 0) {
            int next = a % b;
            a = b;
            b = next;
        }
        return Math.abs(a);
    }

    static boolean isPrimitive(Map<String, Integer> repetitions) {
        int divisor = 0;
        for (int value : repetitions.values()) {
            if (value <= 0) {
                return false;
            }
            divisor = divisor == 0 ? value : gcd(divisor, value);
        }
        return divisor == 1;
    }

    public static void main(String[] args) {
        List<Edge> edges = List.of(
            new Edge("eAB", "A", 2, "B", 1, 0),
            new Edge("eBC", "B", 1, "C", 1, 0),
            new Edge("eCA", "C", 1, "A", 2, 2)
        );

        Map<String, Integer> repetitions = Map.of(
            "A", 1,
            "B", 2,
            "C", 2
        );

        if (!isPrimitive(repetitions)) {
            throw new IllegalStateException("Repetition vector is not primitive");
        }

        if (!isBalanced(edges, repetitions)) {
            throw new IllegalStateException("SDF graph is not balanced");
        }

        Map<String, Integer> initial = new LinkedHashMap<>();
        for (Edge edge : edges) {
            initial.put(edge.name(), edge.initialTokens());
        }

        Map<String, Integer> tokens = new LinkedHashMap<>(initial);
        Map<String, Integer> fired = new LinkedHashMap<>();
        Map<String, Integer> peak = new LinkedHashMap<>(initial);

        for (String actor : repetitions.keySet()) {
            fired.put(actor, 0);
        }

        List<String> schedule = List.of("A", "B", "C", "B", "C");

        for (String actor : schedule) {
            fire(actor, edges, tokens);
            fired.merge(actor, 1, Integer::sum);

            for (Edge edge : edges) {
                peak.put(
                    edge.name(),
                    Math.max(peak.get(edge.name()), tokens.get(edge.name()))
                );
            }
        }

        if (!fired.equals(repetitions)) {
            throw new IllegalStateException("Schedule firing counts do not match q");
        }

        if (!tokens.equals(initial)) {
            throw new IllegalStateException("Final marking differs from initial marking");
        }

        System.out.println("Balanced: true");
        System.out.println("Repetition vector: " + repetitions);
        System.out.println("Schedule: " + schedule);
        System.out.println("Firing counts: " + fired);
        System.out.println("Initial marking: " + initial);
        System.out.println("Final marking: " + tokens);
        System.out.println("Peak tokens: " + peak);
    }
}
~~~

### 8.1. Explaining the Parts of the Checker

**isBalanced** checks the production/consumption equation on every edge. If any edge is unbalanced, the graph does not satisfy the provided repetition vector.

**isPrimitive** checks that all vector components are positive and their greatest common divisor is 1. This ensures the vector is not an integer multiple of a smaller vector.

**fire** checks for sufficient tokens on all inputs first, then consumes and produces. It throws an exception if the schedule asks an actor to fire when a FIFO lacks tokens.

**main** builds the graph, initializes the marking, runs the schedule, counts firings, tracks peak token counts, and verifies the final marking.

This checker focuses on the consistency of a declared graph and a candidate repetition vector. It does not yet solve general systems of equations automatically, validate duplicate actor names/schema errors, or optimize schedules.

## 9. Expected Output

With the chosen graph and schedule, the program must confirm:

~~~text
Balanced: true
Repetition vector: {A=1, B=2, C=2}
Schedule: [A, B, C, B, C]
Firing counts: {A=1, B=2, C=2}
Initial marking: {eAB=0, eBC=0, eCA=2}
Final marking: {eAB=0, eBC=0, eCA=2}
Peak tokens: {eAB=2, eBC=1, eCA=2}
~~~

The print order of Map keys may differ depending on the implementation; the content and values are what must be verified. Using an ordered Map like LinkedHashMap for display results makes output easier to compare.

## 10. Testing Schedules and Token Underflow

Try replacing the valid schedule with several invalid schedules:

| Trial schedule | Expected result | Reason |
| --- | --- | --- |
| A, B, C, B, C | PASS | Every firing has sufficient input and matches vector |
| B, A, C, B, C | FAIL | B needs 1 token on eAB, which is initially empty |
| A, B, B, C, C | PASS | Two firings of B produce enough tokens for two firings of C |
| A, B, C, C, B | FAIL | Second firing of C lacks a second token on eBC |
| A, B, C, B | FAIL | Firing counts do not meet repetition vector and marking is not restored |

A schedule can have multiple valid orderings. The conditions are that every firing has enough tokens and firing counts in the cycle match the repetition vector.

Note: the schedule A, B, B, C, C is also valid for this graph's FIFO counts; the marking after B's second firing has eBC = 2 and C can consume two tokens in a row.

## 11. Negative Checks to Add

A useful checker must prove it rejects bad inputs. Add tests for these cases:

1. **Wrong production rate:** change A's production on eAB from 2 to 3; the old vector is no longer balanced.
2. **Wrong consumption rate:** change B's consumption on eAB from 1 to 2; the edge equation changes.
3. **Zero repetition vector:** set q_A = 0; invalid vector.
4. **Non-primitive vector:** use (2, 4, 4); balanced but not minimal.
5. **Missing initial token:** change eCA initial tokens from 2 to 1; A cannot fire first.
6. **Out-of-order schedule:** run B before A; checker must report missing token on eAB.
7. **Missing firing:** omit the final C; firing count does not match q and marking does not return to initial.
8. **Extra firing:** add another B after the cycle; missing token on eAB.
9. **Wrong final marking:** alter production/consumption or schedule so final state differs from initial state.
10. **Capacity overflow:** set capacity of eAB to 1; running A before B produces two tokens and exceeds capacity.

Do not only test the PASS outcome of a happy path. Negative tests verify that the checker genuinely protects invariants.

## 12. Distinguishing Consistency, Schedulability, and Bounded Buffer

Three properties should be reported separately:

| Property | Meaning | How checked in the project |
| --- | --- | --- |
| Consistency | Total production equals total consumption on each edge per cycle | Balance equations |
| Schedulability | An executable firing schedule exists from the initial marking | Token availability simulation |
| Bounded buffer | Schedule has finite peak occupancy within capacity | Track peak token count and compare against capacity |

A balanced graph may still fail to start if the initial marking is insufficient. A valid schedule may require larger buffers than configured at runtime. Therefore do not collapse these three results into a single boolean in reports.

### 12.1. Token Balance Is Not Full Data Correctness

The checker counts tokens; it does not verify token contents. A network can be balanced in token counts while an actor still computes wrong values or reorders data against business rules.

In a real system, content tests are also needed:
- Which input tokens produce which output tokens.
- Whether values are preserved or transformed correctly.
- Whether FIFOs preserve order.
- Whether actors perform correct side effects or state transitions.
- Whether replay creates duplicates.

## 13. Why Must the Repetition Vector Be Positive Integers?

Firing counts cannot be negative or fractional. The vector q must consist of positive integers. If all components share a common divisor greater than 1, the vector represents a larger cycle than necessary.

For example, (2, 4, 4) is a multiple of (1, 2, 2). Both satisfy the balance equations, yet the second vector is the primitive repetition vector.

For large graphs, you can solve the linear system over rationals and then normalize to the minimal integer vector. If a graph is disconnected, each connected component can have its own independent scaling factor. If the equations conflict or have no positive solution, the graph has no positive repetition vector for the involved actors.

The checker in the example accepts a user-supplied vector; automatically solving the equation system is an extension.

## 14. Changing the Initial Marking and Observing Deadlock

Try these markings:
- eCA = 0: no actor has enough input to start.
- eCA = 1: A still lacks two tokens.
- eCA = 2: A can fire.
- eCA = 3: A can fire, though after one cycle leftover tokens may remain if the schedule does not consume extra; subsequent markings and cycles must be analyzed.

Initial tokens affect startup and operating state. They do not change the rate balance equations, but they can change schedulability and peak buffer usage.

An actor being unable to fire at a moment does not always mean the graph is permanently deadlocked; another actor may still fire and produce the needed tokens. Deadlock occurs when no firing can make progress while the system has not completed according to its contract.

## 15. SDF, CSDF, and Dynamic Dataflow

SDF assumes fixed rates per firing. Some systems have rates that vary by phase or data:
- **Cyclo-Static Dataflow (CSDF):** rates vary according to a known periodic phase pattern.
- **Dynamic Dataflow:** rates or topology depend on data/runtime.
- **Kahn Process Network:** processes communicate over FIFOs with blocking reads/writes, not necessarily having fixed rates like SDF.

Do not apply simple SDF repetition vectors to networks with data-dependent rates without extending the model. If an actor can consume varying numbers of tokens depending on input, analyze the semantics of the corresponding model.

## 16. Extending the Project

Once the basic checker works, you can extend it:

### 16.1. Solving the Repetition Vector Automatically

Build a solver:
1. Create one equation per edge.
2. Pick one actor as the normalizing variable.
3. Propagate q ratios across actors.
4. Detect conflicts when an actor receives two different ratios.
5. Clear denominators to get an integer vector.
6. Divide by the greatest common divisor to obtain the primitive vector.
7. Re-verify every equation.

For complex graphs, use a rational linear system solver and analyze each connected component separately rather than simple propagation.

### 16.2. Finding a Schedule Automatically

A reference scheduler can:
1. List actors whose firing counts have not yet reached q.
2. Pick an actor with sufficient tokens on all inputs.
3. Fire the actor and update the marking.
4. Repeat until every actor reaches q.
5. If unfinished and no actor is enabled, report deadlock at the current marking.

A greedy scheduler can find a schedule, though not necessarily one that minimizes buffer sizes. For large graphs, choosing firing order is a separate optimization problem.

### 16.3. Adding FIFO Capacity

Add capacity to each edge. Before firing, check:
- Inputs have enough tokens to consume.
- After consuming and producing, outputs do not exceed capacity.
- If space is insufficient, the actor must wait or the scheduler picks another actor.

Atomic firing vs. step-by-step consume/produce semantics must be agreed upon. The example checker uses atomic firing: verify inputs first, consume, then produce.

## 17. Acceptance Criteria

The project is considered complete when:

- [ ] The graph has exactly three actors A, B, C and three edges eAB, eBC, eCA.
- [ ] Production/consumption rates are clearly declared.
- [ ] Balance equations for all three edges are written correctly.
- [ ] The primitive repetition vector is (1, 2, 2).
- [ ] The initial marking is (0, 0, 2).
- [ ] Schedule A, B, C, B, C executes without underflow.
- [ ] Firing counts match the repetition vector.
- [ ] Final marking equals initial marking.
- [ ] Peak occupancy is recorded.
- [ ] Negative tests detect invalid schedules and invalid vectors.
- [ ] The report distinguishes consistency, schedulability, and bounded buffer.
- [ ] Clear explanation that token counts do not replace data content testing.

## 18. Extension Exercises

1. Change A's production rate on eAB to 3. Re-solve the equations and state whether a positive repetition vector exists with the remaining rates.
2. Increase A's consumption rate on eCA to 3. Find which rate must change to balance the network.
3. Find all valid sequential schedules for repetition vector (1, 2, 2) with initial marking (0, 0, 2).
4. Compare peak occupancy across the valid schedules.
5. Set eAB capacity = 1 and prove that firing A before B cannot execute under atomic firing.
6. Add an actor D reading results from B without consuming eAB's tokens; model the fork using two separate edges and rewrite the balance equations.
7. Add token payloads and verify actor C actually computes the right feedback value.
8. Add sequence numbers to verify FIFO ordering.
9. Build a greedy scheduler and detect deadlock when no actor is enabled.
10. Write a report comparing SDF with CSDF for an actor having two phases with different production rates.

## 19. Self-Check Questions

1. **What is production rate?** The number of tokens an actor emits on an edge per firing.
2. **What is consumption rate?** The number of tokens an actor takes from an edge per firing.
3. **What is the balance equation for an edge?** Production rate times producer firing count equals consumption rate times consumer firing count.
4. **What is this network's repetition vector?** (1, 2, 2).
5. **Why are two initial tokens needed on eCA?** Actor A needs to consume two tokens for its first firing.
6. **Does a balance vector guarantee an executable schedule?** No; initial marking and token availability must be checked.
7. **What is a marking?** The current number of tokens on each FIFO edge.
8. **Why must the final marking equal the initial marking?** So the firing cycle can repeat with the same token state.
9. **What is peak occupancy used for?** Estimating the FIFO capacity needed for the chosen schedule.
10. **How does SDF differ from dynamic dataflow?** SDF has fixed production/consumption rates per firing; dynamic dataflow has data/runtime-dependent rates.

## 20. Conclusion

This project built a closed-loop SDF network with three actors and three FIFO edges. From production/consumption rates, we formulated balance equations and found the primitive repetition vector (1, 2, 2). Two initial tokens on the feedback edge allow actor A to start; the schedule A, B, C, B, C executes without underflow and returns the final marking to the initial marking.

The key takeaway is to check consistency, schedulability, and bounded buffer separately. Balance equations prove token counts match over a cycle; schedule simulation proves actors have sufficient inputs; peak occupancy reveals how much buffer space is required. When scaling to parallel runtimes or distributed networks, you must also consider actual schedules, capacities, failures, and token payload semantics.
