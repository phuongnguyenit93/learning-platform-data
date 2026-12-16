# The Role of Initial Tokens on Feedback Loops

In the **Synchronous Dataflow (SDF)** model, a network consists of actors (processes/operators) exchanging tokens through directed channels. Each time an actor is activated (*firing*), it consumes and produces predetermined numbers of tokens on each channel. For an acyclic graph, data typically flows from source to sink according to an execution schedule. However, when a graph contains **feedback loops**, an actor may have to read data from a channel that only that very loop produces.

An **initial token** is a token already present on a channel before the loop starts. It represents initial state or delay and can allow the first actor in the cycle to fire. If every actor in the loop waits for a token from the next actor, a feedback loop with no initial tokens can deadlock right at startup.

This lesson belongs to the **Synchronous Dataflow** chapter of the `DATAFLOW_PROGRAMMING` module, focusing on the role of initial tokens in opening feedback loops, determining initial behavior, scheduling, determinism, and deadlock analysis in SDF.

## 1. Learning Objectives

After this lesson, you can:

1. Describe actors, channels, tokens, production rates, and consumption rates in SDF.
2. Explain why a feedback cycle may fail to fire if there are no initial tokens.
3. Track token counts on each channel before and after a firing.
4. Distinguish initial tokens from new input tokens, termination signals, and buffer capacity.
5. Evaluate the impact of initial token counts and values on initial state, delay, and schedulability.
6. Use rate balance equations to verify consistency of an SDF graph.
7. Recognize deadlocks, token starvation, bounded buffers, and limits when deploying the model on real systems.

## 2. Reviewing the Synchronous Dataflow Model

### 2.1. Actors, Channels, and Tokens

An SDF graph is typically described by:

- **Actor:** a computational unit. Each firing runs its logic once.
- **Channel/edge:** a directed channel connecting the output of a sending actor to the input of a receiving actor.
- **Token:** a unit of data transmitted through a channel.
- **Production rate:** number of tokens an actor writes onto a channel in one firing.
- **Consumption rate:** number of tokens an actor takes from a channel in one firing.
- **Initial tokens/delays:** number of tokens already residing on a channel before execution starts.

A key characteristic of SDF is that the numbers of tokens consumed and produced on each edge are **statically determined**. For example, actor A always consumes 2 tokens and produces 3 tokens on one of its firings. This differs from dataflow models where emission/receipt rates change depending on data.

~~~mermaid
flowchart LR
    A["Actor A"] -->|"p = 2 tokens"| C["FIFO channel"]
    C -->|"c = 3 tokens"| B["Actor B"]
~~~

In the model, a firing of B is eligible only when the channel has at least c = 3 tokens. Upon completing the firing, it removes 3 tokens from the channel. Remaining tokens stay in the FIFO in order.

### 2.2. Condition for an Actor to Fire

Suppose actor B has input channels e1, e2, each requiring token counts c1, c2 respectively. B can fire when **all input channels** have enough tokens:

\[
tokens(e_1)\ge c_1
\quad\land\quad
tokens(e_2)\ge c_2
\]

When firing:

- B consumes the corresponding token counts on each input.
- B performs its computation.
- B produces the specified token counts on each output.

In the standard SDF model, these rates do not change across firings of the same actor on the same edge. An actor may require multiple inputs simultaneously; having just one input ready is not enough to fire if another input still lacks tokens.

### 2.3. "Synchronous" Does Not Mean Every Actor Runs at the Same Time

The word "synchronous" in SDF refers to **predetermined token consumption/production rates and deterministic firing semantics**, supporting static analysis and scheduling. It does not require all actors to run on the same clock tick, nor does it mean all firings occur simultaneously on the same CPU.

A runtime can execute firings sequentially, across multiple threads, or distributed across multiple nodes, provided it respects token dependencies and a valid schedule.

## 3. Feedback Loops in an SDF Graph

### 3.1. Feedback Edges Create Cyclic Dependencies

Consider two actors:

- A reads a state token x, computes y = x + 1, then sends y to B.
- B reads y, emits it to an observed output, and sends that same value back to A as the next state.

Graph:

~~~mermaid
flowchart LR
    A["Actor A: x → x + 1"] -->|"1 token"| B["Actor B: forward"]
    B -->|"feedback: 1 token"| A
    B -->|"output: 1 token"| O["Sink"]
~~~

Each firing of A consumes 1 token on the feedback input and produces 1 token to B. Each firing of B consumes 1 token from A, produces 1 token back to feedback, and 1 token to the sink.

The two actors have a cyclic dependency: A needs data from B; B needs data from A. If the feedback channel is empty and both A and B need one token to fire, neither can start yet.

### 3.2. No Initial Tokens: The Loop Cannot Start

Initial state:

| Channel | Initial token count | Required condition |
| --- | ---: | ---: |
| Feedback B → A | 0 | A needs 1 |
| A → B | 0 | B needs 1 |

- A cannot fire because the feedback channel has no tokens.
- B cannot fire because channel A → B has no tokens.
- Neither actor produces data to unlock the other actor.

~~~mermaid
flowchart LR
    A["A: needs 1 token"] -->|"A → B: 0 tokens"| B["B: needs 1 token"]
    B -->|"B → A: 0 tokens"| A
~~~

This is **startup deadlock** for this cycle. Having the scheduler reorder A before B or B before A does not help: firing conditions are not satisfied.

### 3.3. With One Initial Token: The Loop Can Start

Place one token of value x0 = 0 on feedback channel B → A before starting:

~~~mermaid
flowchart LR
    A["A: x → x + 1"] -->|"1 token"| B["B: forward"]
    B -->|"feedback: [x0 = 0]"| A
    B -->|"output"| O["Sink"]
~~~

Now:

1. A reads token 0, computes 1, and writes token 1 onto A → B.
2. B reads token 1, emits 1 to the sink, and writes token 1 onto the feedback channel.
3. A can read token 1, compute 2; B continues forwarding 2.
4. The cycle continues with values 3, 4, ...

Token x0 does more than remove deadlock from the loop; it also defines the **initial state** of the computation. If the initial token is 10, the output sequence will start with 11, 12, ... instead of 1, 2, ...

## 4. Tracking Tokens Across Each Firing

To understand the role of initial tokens, count tokens on each channel rather than only looking at arrows.

Notation:

- eBA: feedback channel from B back to A.
- eAB: channel from A to B.
- eBO: output channel from B to sink.

Each firing of A: consumes 1 from eBA, produces 1 into eAB.

Each firing of B: consumes 1 from eAB, produces 1 into eBA and 1 into eBO.

### 4.1. Progression with One Initial Token

| Step | Event | eBA after step | eAB after step | eBO emitted |
| ---: | --- | ---: | ---: | --- |
| 0 | Initialize eBA = [0] | 1 | 0 | — |
| 1 | A fires: reads 0, produces 1 | 0 | 1 | — |
| 2 | B fires: reads 1, feedback 1 | 1 | 0 | 1 |
| 3 | A fires: reads 1, produces 2 | 0 | 1 | 1 |
| 4 | B fires: reads 2, feedback 2 | 1 | 0 | 1, 2 |
| 5 | A fires: reads 2, produces 3 | 0 | 1 | 1, 2 |
| 6 | B fires: reads 3, feedback 3 | 1 | 0 | 1, 2, 3 |

After each pair of A then B firings, the feedback channel again has one token. The loop maintains its ability to progress.

### 4.2. Tokens Are Data, Not Just an "Enable Flag"

If token 0 is replaced by token 100, the first output is 101. This shows an initial token can hold:

- The initial state value of an algorithm.
- The first data sample in a sequential pipeline.
- A delay value of a signal.
- An initialization value for a filter, accumulator, or iterative computation.

One should not replace an initial token with an arbitrary value merely to make the program run. That value must reflect the **initial semantics** required by the problem.

### 4.3. Multiple Initial Tokens

If the feedback channel contains [x0, x1, x2], actor A may have multiple eligible firings (if corresponding input rates are 1). As A produces results, B may also have multiple ready pieces of work. This can increase the number of firings capable of progressing and the degree of parallelism, depending on network structure.

However, the number of initial tokens also alters the starting data sequence and system state. More tokens are not automatically "better": they may represent multiple valid delay samples, or cause the algorithm to yield results different from the original specification.

## 5. Initial Tokens and the Concept of Delay

In an SDF diagram, the number of initial tokens on an edge is often treated as the **delay** of the edge. With an edge having d initial tokens, the channel starts with d values before the receiving actor performs its first firing.

Example in digital signal processing:

~~~text
x[n] ──> (+) ──> y[n]
         ↑       |
         |       |
         └─ z⁻¹ ─┘
~~~

The z⁻¹ element represents one unit of delay: the output of the previous cycle is fed back as an input for the current cycle. The initial token supplies the value for the state in the first cycle.

An accumulator model can be expressed as:

\[
s[n]=s[n-1]+x[n]
\]

with initial state:

\[
s[-1]=s_0
\]

Without specifying s0, the system does not yet have enough information to compute the first value. An initial token carrying s0 clarifies the initial condition.

**Distinguishing count from value:**

- The count of initial tokens determines how many values are available on the channel before the actor starts.
- The value of each token determines the data/state that the actor consumes.
- Delay in an algorithm usually relates to a token's position in the sample sequence, not merely the total number of tokens.

## 6. Impact of Initial Tokens on Scheduling

### 6.1. Initial Enablement

An actor fires only when all inputs have enough tokens. Therefore, initial tokens can create a set of actors enabled right at startup. If there are no tokens on any edge of a cycle where every actor must read that edge, the loop may be locked.

### 6.2. Repetition Vector and Balance Equations

SDF typically analyzes how many times each actor must fire in one schedule cycle so that token counts on edges return to their initial states.

For edge e from actor u to actor v:

- p(e): number of tokens u produces in one firing.
- c(e): number of tokens v consumes in one firing.
- q(u), q(v): firing counts of the two actors in one schedule iteration (repetition vector).

Balance condition:

\[
q(u)\cdot p(e)=q(v)\cdot c(e)
\]

For example, A produces 2 tokens per firing, B consumes 1 token per firing:

\[
q(A)\cdot 2=q(B)\cdot 1
\]

A minimal repetition vector is q(A)=1, q(B)=2. This means in one balanced schedule cycle, A fires once and B fires twice so that tokens produced/consumed on the edge match.

**Initial tokens cannot fix a rate-imbalanced graph.** They alter the initial state and enablement, whereas the repetition vector equations check long-term consistency of edge rates.

### 6.3. Initial Tokens Do Not Automatically Guarantee a Valid Schedule

Having initial tokens helps unlock some feedback loops, but is not sufficient to conclude the network can always run. We still need to check:

- Whether actors have enough tokens on **all** inputs.
- Whether production/consumption rates are balanced.
- Whether any firing schedule leads the network into a state where no actor is enabled.
- Whether buffer capacity is sufficient for the chosen schedule.
- Whether actor data logic or termination conditions stop progress.

A graph can be consistent in rate equations yet still suffer from scheduling issues or deadlocks due to dependency structure and buffer limits.

### 6.4. Impact on Throughput and Latency

In a feedback loop, initial tokens are the data enabling firings in the cycle to advance. The number of tokens on the loop can affect how many iterations can be in flight concurrently. For actors with differing execution times, the delay count also constrains the loop's throughput bound.

One cannot conclude that "adding a token always increases throughput." The effect depends on total execution time, production/consumption rates, other cycles, resource contention, and buffers. To quantify it, a timed SDF model and a concrete execution schedule are required.

## 7. Deadlock, Token Starvation, and Stream Termination

### 7.1. Deadlock Due to Missing Tokens

Typical situation: A needs one token from B; B needs one token from A; both channels are empty. Neither actor is enabled.

This is structural deadlock in a feedback loop. Adding an initial token can break the deadlock if the token sits on the right channel and the remaining rates/logic allow progress.

### 7.2. Missing Tokens on One of Multiple Inputs

Suppose actor C needs:

- 1 token from A.
- 2 tokens from B.

If A already has 1 token while B has only 1, C still cannot fire. Initial tokens must be analyzed **edge by edge**, not merely by counting total tokens across the entire network.

### 7.3. Deadlock Differs from a Finished Source

A finite source finishing its data can cause the network to stop producing outputs because no new inputs arrive. That can be **normal termination**, not deadlock.

Conversely, if the specification requires continued processing while every actor is blocked due to lack of tokens, the network is deadlocked. Termination signals must be distinguished from ordinary data tokens; do not use a sentinel value like 0 if 0 is also valid data without a dedicated type convention.

## 8. Simulating a Feedback Loop in Java 17

The following example simulates two actors A and B with a 1:1 rate. The feedback channel is initialized with token 0. A increments the value by one, while B forwards the value back to feedback and simultaneously emits it to output.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;

public class SdfFeedback {
    public static void main(String[] args) {
        Deque<Integer> feedback = new ArrayDeque<>();
        Deque<Integer> aToB = new ArrayDeque<>();
        Deque<Integer> output = new ArrayDeque<>();

        // Initial token on edge B -> A.
        feedback.addLast(0);

        for (int iteration = 0; iteration < 5; iteration++) {
            // Actor A: consume 1 from feedback, produce 1 to B.
            if (feedback.isEmpty()) {
                throw new IllegalStateException("A is not enabled");
            }
            int state = feedback.removeFirst();
            int next = state + 1;
            aToB.addLast(next);

            // Actor B: consume 1 from A, produce 1 feedback and 1 output.
            if (aToB.isEmpty()) {
                throw new IllegalStateException("B is not enabled");
            }
            int value = aToB.removeFirst();
            feedback.addLast(value);
            output.addLast(value);

            System.out.println(output.removeFirst());
        }
    }
}
~~~

Output:

~~~text
1
2
3
4
5
~~~

### 8.1. What Does the Code Simulate?

- feedback represents the feedback loop channel B → A.
- aToB represents channel A → B.
- output is the channel for observing results.
- feedback.addLast(0) is the initial token.
- Each iteration performs one firing of A followed by one firing of B.

This is a **sequential static-schedule simulation** illustrating tokens and firings. It is not a parallel SDF runtime: the program explicitly chooses the schedule A then B and has no scheduler automatically finding all enabled actors.

### 8.2. Try Removing the Initial Token

If you remove the line:

~~~java
feedback.addLast(0);
~~~

then the feedback queue is initially empty. A cannot take a token; because the example schedule attempts to fire A first, the program reports `A is not enabled`. B also cannot generate a token on its own because it has no input from A yet.

This is a simple check for startup deadlock in the example. In a real runtime, the scheduler can track the set of enabled actors and report that the network has no remaining usable firings.

## 9. Designing and Testing Initial Tokens

When building an SDF feedback loop, answer in order:

1. **Which actor consumes tokens on the feedback edge?** Determine the consumption rate and firing condition.
2. **Which actor produces the returning tokens?** Determine the production rate and generated token values.
3. **What is the initial state of the algorithm?** Initial tokens must accurately represent that state.
4. **Are there enough tokens for the first actor to fire?** If an actor has multiple inputs, check all edges.
5. **After one firing, how do token counts change?** Track each edge to detect token shortages or excesses.
6. **Is there a valid repetition vector?** Verify production/consumption rate balance.
7. **Is there a deadlock-free schedule with actual buffer capacities?** Check both cycles and memory bounds.

Several useful test cases:

| Test case | Setup | Expected result |
| --- | --- | --- |
| No initial tokens | Feedback channel empty, A/B each need 1 token | No actor in the loop is enabled |
| One token | Feedback channel has [0] | A then B can fire |
| Token with different value | Feedback channel has [10] | Output starts from 11 |
| Multiple initial tokens | Feedback has [0, 10] | Two firings of A may be ready if rates and other inputs allow |
| Missing secondary input | One input sufficient, another lacking | Actor is not yet enabled |
| Imbalanced rates | Production/consumption lack positive repetition vector | No balanced periodic schedule under SDF assumptions |
| Buffer too small | Bounded channel fills before actor needs to read | Writer may block; must check for new deadlocks |

## 10. Distinguishing SDF from KPN and Other Stream Models

| Characteristic | SDF | Classical KPN | Reactive Streams |
| --- | --- | --- | --- |
| Computation unit | Actor with firing | Sequential process | Publisher/operator/subscriber |
| Tokens per firing | Fixed rate, known in advance | Read/write counts may depend on data | Depends on source and operators |
| Reading | Actor needs enough tokens per consumption rate | Blocking read on FIFO | Subscriber receives per demand/protocol |
| Writing | Output token count fixed per production rate | Non-blocking under unbounded channel assumption | Publisher obeys request/cancel |
| Initial token | Represents delay/initial state on edge | Initial tokens can kick off feedback loops | Not a mandatory common concept; can be represented via data/state |
| Scheduling | Can be analyzed and statically scheduled | Processes run via blocking read/write | Runtime coordinates via demand and scheduler |

KPN is more general regarding read/write counts because process behavior can depend on data values. SDF is more restrictive with fixed rates so balance analysis and static scheduling are possible. Reactive Streams focuses on asynchronous data-transfer protocols and backpressure; it does not impose fixed rates or initial-token semantics like SDF.

## 11. Common Design Mistakes

| Symptom | Cause | How to handle |
| --- | --- | --- |
| Feedback loop does not start | No initial tokens on required edge | Identify initial state and place tokens on the right edge |
| Tokens exist yet actor still does not run | Another input has not met its consumption rate | Check token count on each input |
| Adding tokens changes results | Tokens are initial data/state, not enable flags | Choose initialization values per algorithm specification |
| Repeating schedule does not return to initial token state | Production/consumption rates are imbalanced | Solve repetition vector equations |
| Bounded buffer causes deadlock | Writer is blocked in a cycle | Analyze schedule and buffer capacity; do not assume writes never block |
| Confusing termination with deadlock | Not distinguishing EOS from missing tokens | Design explicit termination signals; track whether actors have work left |
| Expecting more tokens to always speed up execution | Ignoring actor times and other bottlenecks | Analyze timed SDF, throughput, and network-wide buffers |

## 12. Practice Exercises

**Scenario:** a signal filter has two actors A and B in a feedback loop:

- A consumes 1 state token from feedback, adds 2, and produces 1 token.
- B consumes 1 token from A, emits the value to the sink, and feeds that value back to feedback.
- Initially the feedback channel holds token 3.

Tasks:

1. Draw the graph containing A, B, the feedback channel, and the sink. Mark the initial token.
2. Compute the first five output values.
3. If the initial token is removed, which actor is enabled? Explain.
4. If the initial token changes from 3 to 10, how do the results change?
5. Suppose A produces 2 tokens per firing while B consumes only 1 token per firing. Find the minimal repetition vector for edge A → B.
6. If B needs 2 tokens from A per firing but channel A → B currently has only 1 token, is B's firing condition satisfied?
7. Explain why capping the feedback buffer at 1 token can affect schedulability when an actor has multiple outputs or a firing must write before reading next.

### Reference Hints

- Outputs starting from initial token 3 are **5, 7, 9, 11, 13**.
- If the initial token is removed and both A and B require tokens on edges before firing, neither actor in the cycle is enabled.
- With initial token 10, outputs start at **12, 14, 16, 18, 20**.
- With A producing 2 and B consuming 1, equation 2q(A) = q(B); minimal repetition vector is q(A)=1, q(B)=2.
- B needs 2 tokens on channel A → B but only 1 is present, so it cannot fire yet.
- Bounded buffers can block writers in a cycle; one must analyze the schedule, operation order, and capacities across the whole network.

## 13. Key Takeaways

- In SDF, each firing consumes and produces **predetermined fixed numbers of tokens** on each edge.
- An **initial token** is data available before execution starts; it can represent initial state or delay of a feedback loop.
- A cycle where every actor waits for a token from the next actor can deadlock without initial tokens.
- Initial tokens affect both **enablement** and **initial values** of the computation; they cannot be substituted arbitrarily.
- Rate balance equations and repetition vectors check long-term consistency; initial tokens do not fix imbalanced rates.
- Having tokens does not guarantee the entire network has a valid schedule; one must check all inputs, buffers, firing order, and termination conditions.
- When moving to real deployment, check bounded buffers, backpressure, deadlocks, state, and execution schedules.

When designing an SDF feedback loop, determine **which actor needs which tokens to fire, which edge holds initial tokens and with what values, and track token counts after each firing**. That approach accurately explains why a loop can start, sustain progress, or deadlock.
