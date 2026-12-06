# Modeling data domains and state spaces with sets

In **Computer Science Mathematical Foundations**, sets provide a precise way to describe the objects a system stores, the values data can take, and the states a program can pass through. When data domains and valid subsets are clearly identified, we can state constraints, validate records, and reason about system behavior using mathematical notation.

This lesson presents how to use sets to model data domains, records, value combinations, state sets, and state transitions. We also examine how to define initial states, final states, reachable states, and system invariants; finally, how to implement a small model in Python and recognize the state-space explosion problem.

## 1. From real-world objects to data domains

A data model begins by identifying the types of objects a problem cares about. Each type is described by a **domain**, that is, the set of values allowed for that type.

For example, an account management system may use the domains:

\[
UserId=\{u_1,u_2,\ldots\},
\]

\[
Role=\{reader,editor,admin\},
\]

\[
AccountStatus=\{active,locked,disabled\}.
\]

UserId is the domain of user identifiers; Role is the domain of roles; AccountStatus is the domain of account statuses. In a concrete model, the identifier domain may be finite if the system considers only a known set of accounts, or be treated as a broader value domain if describing all assignable identifiers.

Domains must fit the data type. If age is a non-negative integer age, we can choose \(\mathbb{N}_0=\{0,1,2,\ldots\}\) as the domain. If price is a monetary amount in the smallest unit, using non-negative integers can avoid floating-point rounding errors. If time requires continuous precision, the domain of real numbers or a time domain with a defined resolution may be more appropriate.

### Data domain vs. current set of values

One must distinguish the domain of possible values from the set of values currently appearing in the data. For example:

- Role is the set of all roles supported by the system.
- AssignedRoles is the set of roles currently assigned to users.

We have \(AssignedRoles\subseteq Role\). If a role has not been assigned to any account yet, it still belongs to the Role domain but does not belong to the current AssignedRoles.

This distinction keeps the system specification clear: the domain defines type-valid values; the current dataset describes existing objects.

## 2. Modeling records with Cartesian products

A record usually contains multiple fields. We can represent the domain of each field as a set, then use the **Cartesian product** to describe all possible value combinations.

For two sets \(A\) and \(B\):

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}.
\]

For three domains, the Cartesian product is:

\[
A\times B\times C
=\{(a,b,c)\mid a\in A,\ b\in B,\ c\in C\}.
\]

Order in a tuple matters because each position corresponds to a defined field. For example, if a tuple is agreed to have the form (user_id, role, status), then (u1, admin, active) carries different information from (u1, active, admin).

Suppose the data domains are:

\[
U=\{u_1,u_2\},\quad R=\{reader,admin\},
\]

\[
S=\{active,locked\}.
\]

All possible record combinations lie in:

\[
U\times R\times S.
\]

A specific set of records is a subset of that product:

\[
UserRecords\subseteq U\times R\times S.
\]

Example:

\[
UserRecords=\{
(u_1,admin,active),
(u_2,reader,locked)
\}.
\]

This model states that only the two value tuples above currently appear in the record set. Other combinations in the domain are possible, yet do not lie in the current UserRecords.

### Constraints on records

Not every combination in the Cartesian product is valid according to business rules. We use a condition to select the valid subset:

\[
ValidRecords=\{r\in U\times R\times S\mid Constraint(r)\}.
\]

For example, if a disabled account is not allowed to hold an active administrator role, the condition can exclude certain tuples. Constraints must be defined concretely; a label like "good account" is insufficient to decide whether a record is valid.

If each user has only one current role and one current status, the record set must satisfy a uniqueness condition on user_id: for two records (u,r1,s1) and (u,r2,s2) both belonging to UserRecords, we must have r1=r2 and s1=s2. If the system allows multiple roles per account, the model should separate the user-role relation into UserRoles as a subset of U × R; then one user can appear in multiple distinct pairs.

### Example in Python

```python
user_records = {
    ("u1", "admin", "active"),
    ("u2", "reader", "locked"),
    ("u3", "editor", "active"),
}

active_users = {
    user_id
    for user_id, role, status in user_records
    if status == "active"
}

print(active_users)  # {'u1', 'u3'}
```

The set user_records represents distinct record tuples. The set comprehension produces active_users by filtering tuples whose status field equals "active" and extracting the user ID. The result set does not duplicate user IDs, consistent with set semantics.

## 3. Using set operations to query data

Once data is modeled with sets, set operations express many familiar query manipulations.

For two sets \(A\) and \(B\):

- **Union** \(A\cup B\): elements belonging to at least one of the two sets.
- **Intersection** \(A\cap B\): elements belonging to both sets.
- **Set difference** \(A\setminus B\): elements belonging to \(A\) that do not belong to \(B\).
- **Complement** \(U\setminus A\): elements in the universal domain \(U\) that do not belong to \(A\).

For example, let Active be the set of active accounts, Admin be the set of accounts with an admin role, and U be the set of all accounts:

\[
ActiveAdmins=Active\cap Admin
\]

is the set of accounts that are both active and have an admin role.

\[
NeedReview=(U\setminus Active)\cup Locked
\]

can represent the group of accounts that are inactive or currently locked, if Locked is a subset of U.

In Python:

```python
active = {"u1", "u2", "u4"}
admins = {"u2", "u3"}
locked = {"u4"}
all_users = {"u1", "u2", "u3", "u4"}

active_admins = active & admins
not_active = all_users - active
needs_review = not_active | locked
```

The operators &, -, and | correspond to intersection, difference, and union of sets in Python. One must ensure the sets being operated on share the same element type and semantic domain; taking the intersection between a set of user IDs and a set of roles, though syntactically valid, is meaningless in this model.

### Sets and database query semantics

The mathematical model of a relation usually treats a relation as a set of tuples, so an exact duplicate tuple does not increase the element count. However, some query languages and database management systems can return results with multiset (bag) semantics, meaning duplicate rows can appear multiple times if the query does not deduplicate. When translating from a set model to SQL, one must distinguish the desired mathematical semantics from actual query behavior; DISTINCT or key constraints may be needed depending on requirements.

## 4. Power sets and configuration choices

The **power set** of \(A\), denoted \(\mathcal{P}(A)\) or \(2^A\), is the set consisting of all subsets of \(A\):

\[
\mathcal{P}(A)=\{X\mid X\subseteq A\}.
\]

For example, if \(A=\{a,b\}\), then:

\[
\mathcal{P}(A)=\{\varnothing,\{a\},\{b\},\{a,b\}\}.
\]

If \(|A|=n\) with \(A\) finite, then:

\[
|\mathcal{P}(A)|=2^n.
\]

Each element of \(A\) has two independent choices: present or not present in a subset. Therefore there are 2 choices per element and \(2^n\) subsets in total.

### Example: set of enabled features

Suppose an application has a set of features:

\[
Features=\{search,export,notifications\}.
\]

A configuration enabling some features is represented by an element of \(\mathcal{P}(Features)\). For example:

\[
Enabled=\{search,notifications\}.
\]

This configuration is a subset of Features. There are \(2^3=8\) distinct toggle configurations in total if the features are independent and each feature has only two states, on or off.

If the features have dependencies, not every subset is valid. For example, export can only be enabled when search is also enabled. Then the set of valid configurations is:

\[
ValidConfigs=\{X\in\mathcal{P}(Features)\mid
export\in X\rightarrow search\in X\}.
\]

We have used a subset of the power set to eliminate configurations violating the constraint.

## 5. System state as an element of a set

A **state** is a sufficient description of the relevant values to determine which situation the system is in at a point in time. The set of all modeled states is called the **state space**, denoted \(S\).

A state may be just a single value, such as the status of an order; or a multi-component tuple, such as order status together with payment status and balance.

If a state consists of three components:

- \(order\in OrderStatus\);
- \(payment\in PaymentStatus\);
- \(amount\in Amount\);

For the amount field, if the monetary amount is stored in the smallest unit and negative numbers are not allowed, we can choose \(Amount=\mathbb{N}_0\). Each field has its own domain, and the model needs to state the meaning of each field clearly.

The initial product domain is:

\[
OrderStatus\times PaymentStatus\times Amount.
\]

The valid state space is the subset satisfying the constraints:

\[
S\subseteq OrderStatus\times PaymentStatus\times Amount.
\]

For example, a shipped order must be paid; a cancelled order may be unpaid or refunded. Combinations that cannot occur under business rules must be excluded from S.

### State as an ordered tuple

If a state is represented by a tuple (order_status, payment_status), field order must be consistent. Two tuples (Paid, Confirmed) and (Confirmed, Paid) must not automatically be treated as the same state, because each position has a different meaning.

When defining a state space, clearly state the meaning of each component, its value domain, and any conditions linking them. If a variable affecting future behavior is omitted, two different situations can mistakenly be merged into the same state.

## 6. Example: order state model

Consider an order system with domains. In this specific example, each state consists only of the pair of order status and payment status:

\[
OrderStatus=\{Draft,Confirmed,Shipped,Cancelled\},
\]

\[
PaymentStatus=\{Unpaid,Paid,Refunded\}.
\]

Taking the Cartesian product gives \(4\times3=12\) pairs of combinations. Yet not all 12 pairs are valid. We define the state space:

\[
S=\{
(Draft,Unpaid),
(Confirmed,Paid),
(Shipped,Paid),
(Cancelled,Unpaid),
(Cancelled,Refunded)
\}.
\]

For example, (Shipped, Unpaid) does not belong to S because the model requires an order to be paid before shipping. (Draft, Refunded) also does not belong to S because the order has not had a payment confirmed, so there is no amount to refund.

The initial state is:

\[
s_0=(Draft,Unpaid).
\]

The set of terminal states can be chosen as:

\[
F=\{(Shipped,Paid),(Cancelled,Unpaid),(Cancelled,Refunded)\}.
\]

The Draft and Confirmed states are not terminal states yet because the workflow can still continue.

## 7. State transition relation

A system changes state through **transitions**. If one state can transition to several other states, we describe this using a **state transition relation**:

\[
T\subseteq S\times S.
\]

The notation \((s,s')\in T\) or \(s\rightarrow s'\) means the system is allowed to transition from state \(s\) to state \(s'\).

With the order example, the transition relation may consist of:

\[
T=\{
((Draft,Unpaid),(Confirmed,Paid)),
((Draft,Unpaid),(Cancelled,Unpaid)),
((Confirmed,Paid),(Shipped,Paid)),
((Confirmed,Paid),(Cancelled,Refunded))
\}.
\]

The transition steps can be represented by a diagram:

```mermaid
flowchart LR
    D[Draft, Unpaid] --> C[Confirmed, Paid]
    D --> X[Cancelled, Unpaid]
    C --> H[Shipped, Paid]
    C --> R[Cancelled, Refunded]
```

Each pair in T describes a valid transition step. The state set shows which situations are valid; the transition relation shows which situations the system is allowed to move from and to.

### Transition function vs. transition relation

If each state has exactly one next state under the rules considered, we can use a transition function:

\[
\delta:S\rightarrow S.
\]

If a state has multiple next choices, or may have no transition at all, the relation \(T\subseteq S\times S\) describes this more flexibly. For example, from (Draft, Unpaid) the user can confirm the order or cancel the order; these are two different choices.

One should not call a relation a function if the same input can be paired with multiple outputs. Conversely, a transition function can be viewed as a special relation in which each input state has exactly one outcome.

### Event-labeled transitions

Sometimes it is necessary to know which event causes a transition. We can define a family of relations \(T_e\), each corresponding to an event \(e\):

\[
T_{confirm},\quad T_{cancel},\quad T_{ship}.
\]

For example, \((s,s')\in T_{ship}\) is valid only when the order has been confirmed and paid. Labeled descriptions help distinguish different operations even though they may produce the same target state.

## 8. Initial, final, and reachable states

A state transition model usually needs to specify:

- \(S\): the set of all valid states.
- \(S_0\subseteq S\): the set of initial states; there may be a single state or multiple starting states.
- \(F\subseteq S\): the set of final states according to the system's goal.
- \(T\subseteq S\times S\): the state transition relation.

A **path** is a sequence of states:

\[
s_0,s_1,\ldots,s_n
\]

such that every consecutive pair satisfies \((s_i,s_{i+1})\in T\). A state \(s\) is called **reachable** from \(S_0\) if there exists a path starting at an initial state and ending at \(s\). A path can have length 0, so every initial state reaches itself.

The set of reachable states is the smallest set \(Reach\subseteq S\) satisfying:

1. \(S_0\subseteq Reach\).
2. If \(s\in Reach\) and \((s,s')\in T\), then \(s'\in Reach\).

This set shows which states can actually occur when running the system from initial conditions. A state can belong to S without belonging to Reach if no valid path leads to it.

### Finding reachable states via graph traversal

For a finite state space, BFS or DFS can be used to traverse from the initial states. Python example:

```python
from collections import deque

start = ("Draft", "Unpaid")
transitions = {
    ("Draft", "Unpaid"): {
        ("Confirmed", "Paid"),
        ("Cancelled", "Unpaid"),
    },
    ("Confirmed", "Paid"): {
        ("Shipped", "Paid"),
        ("Cancelled", "Refunded"),
    },
}

def reachable_states(initial, graph):
    reached = {initial}
    queue = deque([initial])

    while queue:
        state = queue.popleft()
        for next_state in graph.get(state, set()):
            if next_state not in reached:
                reached.add(next_state)
                queue.append(next_state)

    return reached

print(reachable_states(start, transitions))
```

The reached set prevents the algorithm from repeatedly processing an already encountered state. For a finite graph, BFS terminates after all reachable states have been visited. The complexity depends on the number of reachable states and the number of traversed edges, usually written as \(O(|V_r|+|E_r|)\) where \(V_r\) is the set of reachable states and \(E_r\) is the transitions among them.

## 9. State invariants and correctness

A **state invariant** is a property that must hold in every state permitted by the model or in every reachable state, depending on the formulation. Invariants help detect flawed models, check transition rules, and prove that the system does not enter a state violating safety conditions.

For example, with the order above, we can state the invariant:

\[
\forall (o,p)\in S,\quad o=Shipped\rightarrow p=Paid.
\]

In the concrete model, this means every state with order_status equal to Shipped has payment_status equal to Paid.

There are two ways to check:

- If S was defined to consist solely of valid states, check the invariant on every element of S.
- If S is a broader domain and some states are forbidden only during execution, check the invariant on every state reachable from \(S_0\).

### Proving invariants by induction on paths

One way to prove every reachable state satisfies an invariant \(I(s)\) consists of two steps:

1. **Base case:** every initial state satisfies \(I\), i.e., \(\forall s\in S_0, I(s)\).
2. **Preservation:** if \(I(s)\) holds and \((s,s')\in T\), then \(I(s')\) also holds.

From these two conditions, by induction on path length, every reachable state satisfies the invariant. This is the mathematical foundation of many program and protocol verification techniques.

Merely testing a few sample runs without proving the base case and preservation does not prove that the invariant holds for all execution paths.

## 10. How large can a state space get?

The size of the state space depends on the number of components and the number of values each component can take. For finite sets:

\[
|A\times B|=|A|\cdot|B|.
\]

In general, if a state consists of \(k\) components with domains \(D_1,\ldots,D_k\), the size of the product domain is:

\[
\prod_{i=1}^{k}|D_i|.
\]

If there are 5 Boolean variables, the product domain has \(2^5=32\) states. If there are 20 Boolean variables, the number is \(2^{20}=1,048,576\). If a model has many components with dozens of values, the number of combinations can grow very rapidly.

The valid state space is usually a subset of the product domain because constraints eliminate impossible configurations. However, merely adding variables or adding values can cause the number of states to grow exponentially or accumulate enormously. This issue is commonly called **state-space explosion**.

Some ways to reduce the scope needing analysis:

- Eliminate combinations violating constraints immediately when defining S.
- Keep only state components that affect the behavior being checked.
- Merge equivalent states under an equivalence relation proved to preserve the property under consideration.
- Search depth-first, breadth-first, or use appropriate bounds instead of blindly enumerating every combination.
- Use invariants and constraints to prove a group of states is unreachable.

Abstraction must preserve the question being checked. If a variable affecting access permissions is omitted, two states may look identical in the reduced model yet permit different actions in the real system.

## 11. Procedure for building a data and state model

When turning a real-world system into a set-theoretic model, one can follow this sequence:

1. **Identify objects.** List the entities, events, and data types to describe.
2. **Define domains.** For each field, state the set of valid values and the value type.
3. **Choose representation structures.** Use sets of elements for groups of objects, ordered tuples for multi-field records, and Cartesian products for product domains.
4. **Select the valid record set.** Use conditions to exclude tuples violating business constraints.
5. **Define states.** Identify which components completely describe the current situation; form set S as a subset of the product of component domains.
6. **Define initial states and transitions.** Specify S0, T, and the conditions enabling each transition step.
7. **Identify terminal states and invariants.** State clearly which states are considered complete and which properties must always hold.
8. **Check reachability.** Find whether important states can appear from S0; also check forbidden states.
9. **Evaluate size.** Estimate the number of states and choose a suitable traversal or abstraction method.

A good model must retain enough information to answer the question under consideration. If the goal is solely to verify whether the order workflow allows shipping before payment, payment status and shipping status are needed; shipping address or recipient name may not need to be included in the state space for that check.

## 12. Common misconceptions

| Misconception | How to distinguish |
|---|---|
| Treating the value domain as the current dataset | The domain indicates which values are allowed; the record set indicates which combinations currently exist. |
| Treating every element of the Cartesian product as valid | The Cartesian product forms the product domain; the valid set is usually a subset satisfying constraints. |
| Using a set instead of an ordered tuple | Sets do not record order; multi-field records usually need tuples or an equivalent structure to preserve field positions. |
| Treating state as a single field in every system | State can be a multi-component tuple; every value affecting future behavior must be kept. |
| Equating the state set with reachable states | S consists of states valid according to the model; Reach consists of states having a path from initial states. |
| Calling every transition relation a function | A state can have multiple next states; in that case, use a transition relation. |
| Testing only a few runs to conclude an invariant | One must prove the invariant holds in initial states and is preserved across all valid transitions. |
| Ignoring the size of the domain product | The number of combinations can grow very rapidly when adding state components. |

## 13. Self-check

**Question 1.** If \(UserId=\{u_1,u_2\}\), \(Role=\{reader,admin\}\), and \(Status=\{active,locked\}\), how many record tuples are in the domain \(UserId\times Role\times Status\)?

**Hint:** There are \(2\times2\times2=8\) combination tuples before applying business constraints.

**Question 2.** Why is the set of valid records usually a subset of the Cartesian product?

**Hint:** The Cartesian product contains all value combinations according to field domains; business constraints can eliminate invalid combinations.

**Question 3.** With three independent toggleable features, how many elements does the configuration set have?

**Hint:** There are \(2^3=8\) subsets of the set of three features.

**Question 4.** Distinguish the state set S and the reachable state set Reach.

**Hint:** S is all states considered valid by the model; Reach consists only of states having a path from initial states under the transition relation.

**Question 5.** When should a transition function be used and when should a transition relation be used?

**Hint:** Use a function when each input state determines a unique next state. Use a relation when there are multiple choices or no transition.

**Question 6.** To prove a property is an invariant across all reachable states, what needs to be proved?

**Hint:** Prove that every initial state satisfies the property and every transition from a state satisfying the property leads to a state that continues to satisfy the property.

**Question 7.** Why can a state space grow very rapidly when adding Boolean variables?

**Hint:** Each Boolean variable doubles the number of combinations; with n independent variables there are \(2^n\) configurations.

## 14. Connection to upcoming topics

Set-based modeling lays the foundation for studying relations, functions, and graphs. A record set is a relation on a product of domains; a transition relation is a subset of \(S\times S\); a transition function is a special case with a unique output. State spaces and invariants connect directly to inductive proofs, program verification, and search algorithm analysis.

When designing a model, identify data domains first, describe record sets and constraints, and determine the values needed to represent states. Then, use transition relations to describe behavior and use invariants to verify correctness. This organization turns a real-world system into a mathematical structure that can be analyzed and verified.