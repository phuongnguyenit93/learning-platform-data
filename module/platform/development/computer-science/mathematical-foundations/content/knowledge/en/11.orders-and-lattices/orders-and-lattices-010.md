# Fixed points and iterative convergence to steady states

Many systems are described by a state and a rule that updates that state. We apply the rule, receive a new state, and then continue updating. If at some point the state no longer changes, we reach a **fixed point** of the update rule. This idea is the foundation for modeling information propagation, program analysis, closure computation, solving logical equation systems, and state synchronization in software.

In discrete mathematics, fixed points are studied alongside order relations and lattice structures. Order relations allow comparing states; lattices provide least upper bounds and greatest lower bounds; monotonicity of the update rule helps control the direction of change across each iteration. When the state domain has finite height, an appropriate ascending or descending process must stop after finitely many steps.

## 1. States and fixed points

### 1.1. State update rule

Let \(L\) be the set of possible states. An update rule is a function:

\[
F:L\rightarrow L.
\]

If the current state is \(x\), after one update we obtain:

\[
x_1=F(x).
\]

Applying the rule repeatedly:

\[
x_0,\quad x_1=F(x_0),\quad
x_2=F(x_1),\quad\ldots
\]

We can write compactly:

\[
x_{n+1}=F(x_n).
\]

This is an iterative process. The initial state \(x_0\) and the rule \(F\) together determine the generated sequence of states.

### 1.2. Definition of a fixed point

An element \(x^*\in L\) is called a **fixed point** of \(F\) if:

\[
\boxed{F(x^*)=x^*.}
\]

When the system is in state \(x^*\), applying the update rule does not change the state.

For example, on the set of real numbers, consider:

\[
F(x)=\frac{x+4}{2}.
\]

A fixed point satisfies:

\[
\frac{x+4}{2}=x
\quad\Longleftrightarrow\quad x=4.
\]

Thus 4 is the unique fixed point of this function.

### 1.3. Fixed points and steady states

In discrete update models, a fixed point is a state that does not change after one application of the rule. However, in fields such as dynamical systems, the word “steady” or “stable” can carry a stronger meaning: if the state is perturbed by a small amount, whether subsequent updates bring it back near the fixed point.

Therefore, we must distinguish:

- **Fixed point:** a state satisfying \(F(x^*)=x^*\).
- **Convergence to a fixed point:** the iterative sequence approaches \(x^*\) according to an appropriate notion of distance or order.
- **Stability under perturbation:** states near \(x^*\) remain near it or move toward it according to a defined criterion.

A fixed point is not automatically an attractor or stable under all perturbations. Concluding that requires additional conditions on the update function and the structure of the state space.

## 2. Order relations and lattices

### 2.1. Partial order relations

A relation \(\preceq\) on a set \(L\) is a partial order if it has three properties:

1. **Reflexivity:** \(x\preceq x\) for all \(x\in L\).
2. **Antisymmetry:** if \(x\preceq y\) and \(y\preceq x\), then \(x=y\).
3. **Transitivity:** if \(x\preceq y\) and \(y\preceq z\), then \(x\preceq z\).

The notation \(x\preceq y\) does not necessarily mean \(x\) is a number smaller than \(y\). It can represent an inclusion relation, level of information, set of granted permissions, or set of known states.

For example, on the power set \(\mathcal{P}(U)\), we use the inclusion relation:

\[
A\preceq B\quad\Longleftrightarrow\quad A\subseteq B.
\]

State \(A\) contains fewer than or equal to as many elements as state \(B\). This relation is a partial order.

### 2.2. Least element and greatest element

An element \(\bot\in L\) is the least element (bottom) if:

\[
\bot\preceq x\quad\forall x\in L.
\]

An element \(\top\in L\) is the greatest element (top) if:

\[
x\preceq\top\quad\forall x\in L.
\]

In the power set \(\mathcal{P}(U)\) with the inclusion relation:

- \(\bot=\varnothing\), because the empty set is a subset of every set.
- \(\top=U\), because every subset of \(U\) lies inside \(U\).

The least element usually represents a state with no information yet or no facts confirmed yet. The greatest element can represent a state containing all information or all possibilities under consideration.

### 2.3. Upper bounds and lower bounds

For two elements \(x,y\in L\):

- An upper bound of them is an element \(u\) such that \(x\preceq u\) and \(y\preceq u\).
- A lower bound of them is an element \(l\) such that \(l\preceq x\) and \(l\preceq y\).

The **least upper bound** (supremum) is denoted \(x\sqcup y\), if it exists. It is an upper bound less than or equal to every other upper bound.

The **greatest lower bound** (infimum) is denoted \(x\sqcap y\), if it exists. It is a lower bound greater than or equal to every other lower bound.

### 2.4. Lattices

A partially ordered set \(L\) is a **lattice** if every pair of elements \(x,y\in L\) has:

- A least upper bound \(x\sqcup y\).
- A greatest lower bound \(x\sqcap y\).

For example, the power set \(\mathcal{P}(U)\) is a lattice:

\[
A\sqcup B=A\cup B,\qquad
A\sqcap B=A\cap B.
\]

If \(U\) is finite, \(\mathcal{P}(U)\) is also finite. This is a suitable structure for modeling sets of facts, permission sets, or discovered state sets.

### 2.5. Complete lattices

A lattice \(L\) is a **complete lattice** if every subset \(S\subseteq L\), including the empty set, has a least upper bound and a greatest lower bound.

In a complete lattice:

- The least upper bound of \(S\) is denoted \(\bigsqcup S\).
- The greatest lower bound of \(S\) is denoted \(\bigsqcap S\).
- For the empty set, \(\bigsqcup\varnothing=\bot\) and \(\bigsqcap\varnothing=\top\).

Every power set \(\mathcal{P}(U)\) with the inclusion relation is a complete lattice:

\[
\bigsqcup \mathcal{S}=\bigcup_{S\in\mathcal{S}}S,
\qquad
\bigsqcap \mathcal{S}=\bigcap_{S\in\mathcal{S}}S,
\]

with the convention that the intersection of an empty family equals \(U\).

## 3. Monotone functions on ordered sets

### 3.1. Definition of monotonicity

A function \(F:L\rightarrow L\) is **monotone** if:

\[
x\preceq y\quad\Longrightarrow\quad
F(x)\preceq F(y).
\]

In other words, if state \(y\) contains at least as much information as \(x\), then after updating, \(F(y)\) still contains at least as much information as \(F(x)\).

Monotonicity does not mean \(F(x)\succeq x\) for all \(x\). It only preserves the order between two inputs. The condition \(x\preceq F(x)\) is a separate condition, often referred to as \(x\) being a post-fixed point.

### 3.2. Example of a monotone function on a power set

Given \(U=\{a,b,c\}\) and an initial set of facts \(S_0=\{a\}\). Consider:

\[
F(X)=S_0\cup X.
\]

If \(X\subseteq Y\), then:

\[
S_0\cup X\subseteq S_0\cup Y.
\]

Hence \(F\) is monotone.

The fixed points of \(F\) are all sets \(X\) containing \(S_0\), because:

\[
F(X)=X
\quad\Longleftrightarrow\quad
S_0\subseteq X.
\]

The least fixed point is \(S_0\).

### 3.3. Example of a non-monotone function

On \(\mathcal{P}(\{a,b\})\), consider:

\[
F(X)=U\setminus X.
\]

We have \(\varnothing\subseteq\{a\}\), yet:

\[
F(\varnothing)=U,\qquad
F(\{a\})=\{b\}.
\]

\(U\subseteq\{b\}\) does not hold, so \(F\) is not monotone under the inclusion relation.

This example shows that taking the complement reverses the direction of inclusion, so theorems for monotone functions cannot be applied by default.

## 4. Bottom-up iteration to find the least fixed point

### 4.1. Ascending iterative process

Suppose \(L\) has a least element \(\bot\), and \(F:L\rightarrow L\) is a monotone function. We start from:

\[
x_0=\bot
\]

and iterate:

\[
x_{n+1}=F(x_n).
\]

Since \(\bot\preceq x_1\) by definition of the least element. Because \(F\) is monotone, from \(x_0\preceq x_1\) it follows that:

\[
x_1=F(x_0)\preceq F(x_1)=x_2.
\]

Repeating the argument:

\[
x_0\preceq x_1\preceq x_2\preceq\cdots.
\]

Therefore, the sequence of states is non-decreasing in the order.

### 4.2. Why does the iterative sequence not skip the least fixed point?

Suppose \(y\) is an arbitrary fixed point of \(F\), i.e., \(F(y)=y\). Since \(\bot\preceq y\), we have:

\[
x_0=\bot\preceq y.
\]

If \(x_n\preceq y\), monotonicity gives:

\[
x_{n+1}=F(x_n)\preceq F(y)=y.
\]

By induction:

\[
x_n\preceq y\quad\forall n\in\mathbb{N}.
\]

If the iterative sequence reaches a steady state \(x^*\), then \(x^*\preceq y\) for every fixed point \(y\). Thus \(x^*\) is the least fixed point.

### 4.3. Finite convergence on finite lattices

If \(L\) is finite and \(F\) is monotone, the sequence starting from \(\bot\) is an ascending sequence:

\[
x_0\preceq x_1\preceq x_2\preceq\cdots.
\]

In a finite lattice, there cannot be an infinite strictly ascending sequence. Therefore, there must exist an index \(k\) such that:

\[
x_k=x_{k+1}.
\]

By the iteration rule:

\[
F(x_k)=x_{k+1}=x_k.
\]

Thus \(x_k\) is a fixed point. From the argument in the previous section, it is the least fixed point of \(F\).

The finiteness condition can be relaxed to the condition of **finite height**: there does not exist a strictly ascending chain of arbitrary length. A lattice can have infinitely many elements yet still have finite height; in that case any strictly ascending sequence must still stop after a bounded number of steps.

### 4.4. Example on a finite lattice

Consider the chain lattice:

\[
L=\{0,1,2,3\},\qquad 0\preceq1\preceq2\preceq3.
\]

Define:

\[
F(x)=\min(x+1,3).
\]

Starting from the least element \(x_0=0\):

| Iteration | State |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 2 | 2 |
| 3 | 3 |
| 4 | 3 |

Since \(F(3)=3\), the algorithm stops at the fixed point \(x^*=3\). In this example, 3 is the unique fixed point.

### 4.5. Least fixed point and greatest fixed point

When iterating bottom-up, we find the least fixed point if the conditions of the argument are satisfied. Similarly, if \(L\) has a greatest element \(\top\), we can iterate top-down:

\[
x_0=\top,\qquad x_{n+1}=F(x_n).
\]

With monotone \(F\), the sequence will descend:

\[
\top\succeq x_1\succeq x_2\succeq\cdots.
\]

If the process stops, the fixed point reached is the greatest fixed point. The two iteration directions are commonly used for two different types of analysis: accumulating information from an empty state, or gradually eliminating states from an initial candidate set.

## 5. Knaster–Tarski theorem

### 5.1. Statement

A foundational result of order theory is the **Knaster–Tarski fixed-point theorem**:

> If \(L\) is a complete lattice and \(F:L\rightarrow L\) is monotone, then the set of fixed points of \(F\) is non-empty and itself forms a complete lattice.

In particular, \(F\) has a least fixed point and a greatest fixed point.

This theorem guarantees the existence of fixed points in a complete lattice, even when the lattice has infinitely many elements and the iterative process does not necessarily stop after finitely many steps.

### 5.2. Characterization of the least fixed point

An element \(x\) is called a **pre-fixed point** if:

\[
F(x)\preceq x.
\]

The set of pre-fixed points is denoted:

\[
P=\{x\in L\mid F(x)\preceq x\}.
\]

In a complete lattice, the least fixed point can be characterized by:

\[
\operatorname{lfp}(F)=\bigsqcap P.
\]

That means taking the greatest lower bound of all pre-fixed points. Similarly, with the set of post-fixed points:

\[
Q=\{x\in L\mid x\preceq F(x)\},
\]

the greatest fixed point is:

\[
\operatorname{gfp}(F)=\bigsqcup Q.
\]

Here \(\operatorname{lfp}\) is least fixed point and \(\operatorname{gfp}\) is greatest fixed point.

### 5.3. Why is the theorem useful?

In a program analysis model, we often want to find the smallest amount of information sufficient to satisfy all inference rules. The least fixed point represents precisely the smallest closed result generated from those rules.

In a safety problem, we may want to find the largest set of states that still satisfies a safety condition across all transition steps. The greatest fixed point usually fits this modeling approach.

The Knaster–Tarski theorem guarantees that those two mathematical objects exist when the state domain is a complete lattice and the update function is monotone. It does not say that a program computing them will always halt after finitely many steps.

## 6. When does infinite iteration still yield a fixed point?

### 6.1. A complete lattice is not enough to guarantee finite iteration

On an infinite complete lattice, an ascending sequence may not stabilize after finitely many steps. For example, on the interval \([0,1]\) with the usual order, consider:

\[
F(x)=\frac{x+1}{2}.
\]

Starting from \(x_0=0\):

\[
x_1=\frac12,\quad
x_2=\frac34,\quad
x_3=\frac78,\quad\ldots
\]

We have:

\[
x_n=1-\frac{1}{2^n}.
\]

The sequence approaches 1 yet \(x_n\ne1\) for every finite \(n\). The fixed point is 1, but the iterative process does not reach exactly 1 after a finite number of steps.

This example distinguishes two conclusions:

- **Finite termination:** there exists \(k\) such that \(x_k=x_{k+1}\).
- **Convergence:** the sequence approaches a limit under a topological or order structure under consideration.

The two concepts are not equivalent.

### 6.2. Scott continuity

To relate the least fixed point to the limit of the iterative sequence on a complete lattice, we need a condition stronger than monotonicity. A commonly used condition is **Scott continuity**.

A monotone function \(F\) on a lattice with a least element is called Scott-continuous if it preserves the least upper bound of appropriate directed ascending chains. For an ascending chain:

\[
x_0\preceq x_1\preceq x_2\preceq\cdots,
\]

this condition takes the form:

\[
F\left(\bigsqcup_{n\in\mathbb{N}}x_n\right)
=\bigsqcup_{n\in\mathbb{N}}F(x_n).
\]

With a complete lattice and a Scott-continuous function, Kleene's theorem states:

\[
\operatorname{lfp}(F)
=\bigsqcup_{n\in\mathbb{N}}F^n(\bot).
\]

Here \(F^0(\bot)=\bot\) and \(F^{n+1}(\bot)=F(F^n(\bot))\).

In other words, the least fixed point equals the least upper bound of the entire iterative sequence starting from \(\bot\). The result may be a limit of infinitely many steps rather than a state that a finite loop has reached.

### 6.3. Distinguishing three guarantees

When analyzing an iterative model, identify which guarantee you have:

| Condition | Usable conclusion |
|---|---|
| \(F\) monotone on a complete lattice | Least and greatest fixed points exist by Knaster–Tarski |
| \(F\) monotone, starting from \(\bot\), lattice has finite height | Iterative sequence ascends and stabilizes after finitely many steps |
| \(F\) Scott-continuous on an appropriate complete lattice | Least fixed point equals the supremum of the iterative sequence from \(\bot\) |

One should not substitute one condition for another. In particular, monotonicity alone does not guarantee that iteration on an infinite lattice will halt after finitely many steps.

## 7. Fixed-point models in program analysis

### 7.1. Set of reachable states

Consider a directed graph \(G=(V,E)\), where \(V\) is the set of states and \((u,v)\in E\) means the system can transition from \(u\) to \(v\). Let \(I\subseteq V\) be the set of initial states.

Define the operator:

\[
F(X)=I\cup\{v\in V\mid
\exists u\in X,\;(u,v)\in E\}.
\]

Given a set \(X\) of known states, \(F(X)\) adds the initial states and every state reachable in one step from \(X\).

The function \(F:\mathcal{P}(V)\rightarrow\mathcal{P}(V)\) is monotone: if \(X\subseteq Y\), every state reachable from \(X\) is also reachable from \(Y\), so \(F(X)\subseteq F(Y)\).

### 7.2. Iterating to find all reachable states

Start:

\[
X_0=\varnothing,\qquad X_{n+1}=F(X_n).
\]

The iterations successively add:

- \(X_1\): initial states.
- \(X_2\): initial states and states reachable in one step.
- \(X_3\): states reachable in at most two steps.
- Continue until there are no new states.

For example, given:

\[
V=\{a,b,c,d\},\quad I=\{a\},
\]

and the edges:

\[
E=\{(a,b),(a,c),(b,d)\}.
\]

We have:

| Iteration | State set |
|---:|---|
| \(X_0\) | \(\varnothing\) |
| \(X_1\) | \(\{a\}\) |
| \(X_2\) | \(\{a,b,c\}\) |
| \(X_3\) | \(\{a,b,c,d\}\) |
| \(X_4\) | \(\{a,b,c,d\}\) |

Since \(X_4=X_3\), the state set has stabilized. The least fixed point is:

\[
X^*=\{a,b,c,d\}.
\]

This is precisely the set of all states reachable from \(a\).

### 7.3. Proving correctness of the result

To confirm that the obtained fixed-point set is indeed the set of reachable states, we need two directions:

1. Every state added by the algorithm is reachable: this holds because initial states are reachable, and each step only adds states with an edge from an already reachable state.
2. Every reachable state is added: if a state has a path of length \(k\) from \(I\), then after at most \(k+1\) iterations, that state is included in the set.

For a finite graph, the process of adding states will halt because every non-stabilized iteration must add at least one new element of \(V\). Upon halting, we have a set closed under the state transition relation and containing \(I\).

### 7.4. Queue-based implementation

An efficient implementation uses a queue to process only new states:

    def reachable(start, successors):
        seen = set(start)
        queue = list(start)
        head = 0

        while head < len(queue):
            state = queue[head]
            head += 1
            for nxt in successors(state):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)

        return seen

The set of discovered states grows monotonically under inclusion. Each state is added to the queue at most once, so for a finite graph the algorithm terminates.

This algorithm is a practical implementation of computing the least fixed point of the reachability operator. The queue avoids rescanning the entire set of states in every iteration.

## 8. Applications in data and program analysis

### 8.1. Dataflow analysis

A compiler needs to know which facts can hold at each point in a program. For example:

- Which variables have definitely been assigned values?
- Which expressions may have computed results available?
- Which definitions can reach a statement?

Each point in the program can be associated with an element of a lattice of facts. Dataflow equations describe how facts are propagated across control-flow edges. Solving the equations via monotone iteration finds a fixed point representing the analysis result.

With a finite domain of facts, such as the power set of a finite set of variables, appropriate ascending or descending iteration will stop after finitely many steps.

### 8.2. Permission propagation and dependency relations

In a permission system, a role can inherit permissions from another role. We can define an operator that takes the current permission set and adds all permissions inferred from inheritance rules.

Starting from the initial permission set and applying the operator until no new permissions remain. If the operator is monotone and the permission domain is a finite set, the process stops at the smallest closed permission set satisfying the rules.

This model also applies to:

- Label and attribute propagation.
- Computing the closure of a relation.
- Finding dependencies inferred from a rule set.
- Computing reachable components in a graph.

### 8.3. Computing closures

Given a set of inference rules. If new elements can be inferred from elements in \(X\), define \(F(X)\) to be \(X\) unioned with all directly inferred results.

A fixed point \(X^*\) satisfies:

\[
F(X^*)=X^*.
\]

This means the set \(X^*\) is closed under the rules: applying rules further produces no new information.

If starting from \(\bot=\varnothing\) and \(F\) is monotone, the result is the smallest closure containing the initial facts. Minimality ensures we do not add unnecessary information beyond what the rules infer.

## 9. Greatest fixed point and safety models

### 9.1. Safe state sets

Suppose a system has state set \(V\), transition relation \(E\), and \(Safe\subseteq V\) is the set of states satisfying a safety condition.

Define:

\[
\operatorname{Pre}_{\forall}(X)
=\{s\in V\mid
\forall t,\;(s,t)\in E\rightarrow t\in X\}.
\]

This is the set of states from which every valid next transition leads to a state in \(X\).

Consider the operator:

\[
G(X)=Safe\cap\operatorname{Pre}_{\forall}(X).
\]

If \(X\subseteq Y\), we have \(\operatorname{Pre}_{\forall}(X)\subseteq\operatorname{Pre}_{\forall}(Y)\), so \(G\) is monotone.

### 9.2. Top-down iteration

Start from:

\[
X_0=V,\qquad X_{n+1}=G(X_n).
\]

The first step removes unsafe states. Subsequent steps remove states that can transition to a state that has already been removed. Once stabilized, the remaining set is the greatest fixed point of \(G\).

For a finite system, the process stops after finitely many steps because every changing step must remove at least one state. The resulting set represents the states that are safe under the criterion that every next transition stays within the safe set.

### 9.3. Why use the greatest fixed point?

In reachability problems, we usually want to find the smallest set containing the initial states and closed under transitions. In safety problems, we usually want to retain the largest set consisting of states satisfying the condition and not leading outside that set.

The two problems have different iteration directions:

- Iterate from \(\bot\) to accumulate what is definitely inferred.
- Iterate from \(\top\) to gradually eliminate what cannot satisfy the condition.

Choosing the least or greatest fixed point depends on the meaning of the order and the question to be answered.

## 10. Conditions for an iterative model to work properly

When building an iterative model, check the following conditions:

1. **Clear state domain:** identify the set \(L\) and the meaning of each element.
2. **Appropriate order:** specify what \(x\preceq y\) represents.
3. **Self-mapping rule:** \(F\) must take a state in \(L\) and return a state also in \(L\).
4. **Monotonicity:** prove \(x\preceq y\Rightarrow F(x)\preceq F(y)\) if using monotone fixed-point theorems.
5. **Appropriate starting point:** for a bottom-up ascending sequence, start at \(\bot\); for a top-down descending sequence, start at \(\top\).
6. **Termination or convergence condition:** establish finite lattice, finite height, or appropriate continuity condition.
7. **Stopping criterion:** check \(x_{n+1}=x_n\), or a clearly defined convergence condition.

Not every update rule is monotone. Not every iterative sequence is ascending or descending. Without proving these conditions, iteration can oscillate or enter a cycle.

### 10.1. Oscillation example when monotonicity is missing

On the lattice \(\mathcal{P}(\{a,b\})\), consider the complement function:

\[
F(X)=U\setminus X,\qquad U=\{a,b\}.
\]

Starting from \(X_0=\{a\}\):

\[
\{a\}\rightarrow\{b\}\rightarrow\{a\}\rightarrow\cdots.
\]

The process creates a cycle of length 2 and does not reach a fixed point. The complement function is not monotone under the inclusion relation, so conclusions about bottom-up ascending sequences cannot be applied.

### 10.2. Checking a fixed point is not proving the desired fixed point

A state satisfying \(F(x)=x\) only proves it is a fixed point. If the problem requires the least or greatest fixed point, one must additionally prove its relation to every other fixed point.

Similarly, a program halts when no further updates change the data. That proves the current state is a fixed point of the implemented rule, yet does not prove the implemented rule matches the original specification.

## 11. Procedure to design and prove an iterative model

A solution can be organized in sequence:

1. **Describe the state:** clearly state what information each state stores.
2. **Define the order:** explain when one state contains at least the information of another state.
3. **Define the operator:** write \(F(x)\) by formula or rule.
4. **Prove monotonicity:** take arbitrary \(x\preceq y\) and deduce \(F(x)\preceq F(y)\).
5. **Choose iteration direction:** use \(\bot\) for an ascending process or \(\top\) for a descending process.
6. **Prove the sequence is directed:** use monotonicity and the relation between the initial element and its image.
7. **Prove termination or convergence:** rely on finiteness, finite height, or continuity conditions.
8. **Verify the fixed-point property:** check \(F(x^*)=x^*\).
9. **Prove minimality or maximality:** compare \(x^*\) against other fixed points.
10. **Connect to requirements:** explain why the fixed point represents the sought state.

This sequence separates three questions that are often mixed up: whether a fixed point exists, whether iteration can find it, and whether the result matches the problem's intended meaning.

## 12. Common mistakes

- **Confusing a fixed point with an attractor:** \(F(x^*)=x^*\) does not automatically guarantee nearby states move toward \(x^*\).
- **Confusing monotone with strictly increasing:** monotonicity only preserves order between inputs.
- **Failing to state the order relation:** the concepts of least, greatest, ascending, and descending depend on the relation being used.
- **Starting from an arbitrary state:** with a monotone function, an arbitrary starting point does not necessarily produce an ascending or descending sequence.
- **Assuming a complete lattice guarantees finite termination of iteration:** an infinite lattice can have an ascending sequence that does not stabilize in finitely many steps.
- **Confusing convergence with termination:** a sequence can approach a limit without ever reaching the exact limit at a finite step.
- **Using the Knaster–Tarski theorem without a complete lattice or monotonicity:** all hypotheses must be verified.
- **Confusing the least fixed point with the least element of the entire lattice:** the least fixed point is only least within the set of fixed points.
- **Checking only the stopping condition:** one must also prove that the fixed-point result meets the system's specification.
- **Ignoring unreachable states:** in reachability analysis, only states inferred from the initial states belong to the least fixed point.

## 13. Self-check

1. Define a fixed point of a function \(F:L\rightarrow L\).
2. Distinguish a fixed point from an attractor or a state stable under perturbation.
3. What condition must a monotone function on an ordered set satisfy?
4. In the power set lattice \(\mathcal{P}(U)\), what are the least and greatest elements?
5. Why does iterating a monotone function from \(\bot\) produce a non-decreasing sequence?
6. What condition guarantees that an ascending iterative sequence stops after finitely many steps?
7. What does the Knaster–Tarski theorem guarantee?
8. Why does an infinite complete lattice not automatically guarantee finite iteration?
9. In the graph reachability problem, what does the operator \(F(X)\) mean?
10. When should we look for the greatest fixed point instead of the least fixed point?

**Suggested answers:**

1. \(x^*\) is a fixed point if \(F(x^*)=x^*\).
2. A fixed point only states that the update does not change the state; an attractor or stability also requires behavior of neighboring states.
3. If \(x\preceq y\) then \(F(x)\preceq F(y)\).
4. \(\bot=\varnothing\), \(\top=U\).
5. Because \(\bot\preceq F(\bot)\), and then monotonicity preserves the relation across every iteration.
6. A finite lattice or finite height, together with monotonicity and initialization from \(\bot\).
7. Every monotone function on a complete lattice has a least fixed point and a greatest fixed point.
8. There may exist an infinite ascending sequence that only approaches an upper bound without attaining it at a finite step.
9. It takes the union of the initial states with all states reachable in one step from the current set.
10. When needing to keep the largest set satisfying an invariant condition, such as the set of safe states under all transitions.

## 14. Connection to upcoming topics

Fixed points connect order relations, lattices, monotonicity, and iterative models into a unified method for solving steady-state problems. Iterating from the least element usually constructs the least fixed point by accumulating information; iterating from the greatest element usually finds the greatest fixed point by eliminating unsuitable possibilities.

In computer science, this model is used to compute reachable states, analyze dataflow, infer permissions, compute closures, and verify safety conditions. When applying it, clearly prove the state domain, the order, monotonicity, and the termination or convergence condition before interpreting the result as a steady state.
