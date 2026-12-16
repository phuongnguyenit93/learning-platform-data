# Recursive Rules and Transitive Relation Inference

Many relations in data do not exist only directly; they are also derived across a chain of other relations. An employee reports directly to a manager; that manager reports to someone else. One city connects to the next via a route; from individual road segments, we want to know whether it is possible to travel from point A to point B. One person is an ancestor of another through multiple parent generations.

If we only write separate cases for a fixed number of steps, the program quickly becomes verbose and cannot handle arbitrary depth. **Recursive rules** allow defining a relation in terms of itself. When combined with initial facts, the inference engine can repeatedly apply rules until no new results are found. This reasoning is the foundation for computing transitive relations, transitive closure, and graph reachability.

## 1. From direct relations to derived relations

Suppose we have facts about parent relationships:

```prolog
parent(anna, ben).
parent(ben, chi).
parent(chi, dung).
```

These facts describe only direct relationships. From them, we want to infer the ancestor relation:

- Anna is a direct ancestor of Ben.
- Anna is an ancestor of Chi because Anna is a parent of Ben and Ben is a parent of Chi.
- Anna is also an ancestor of Dung across multiple generations.

If we only write rules for parents and grandparents, we would have to anticipate the depth of the relation in advance. Yet ancestry can span any number of generations. Recursion captures the true nature of the requirement: a person is an ancestor of another if they are a direct parent, or if they are a parent of someone who is an ancestor of that other person.

```prolog
ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
```

The two rules have two distinct roles:

- **Base rule:** `ancestor(X, Y) :- parent(X, Y).` defines ancestry when a direct parent relationship exists.
- **Recursive rule:** `ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).` derives longer ancestry relations by combining a direct step with an already-known result.

The base rule creates the starting point for inference. The recursive rule extends results. If there is only a recursive rule with no base rule or facts providing a starting point, the engine cannot derive new relations from that rule.

## 2. A rule is a logical clause

In Prolog- or Datalog-style syntax, a rule generally takes the form:

```text
head :- body.
```

This can be read as: "head is true if all conditions in body are true". The `:-` symbol is read as "if". Uppercase identifiers like `X`, `Y`, `Z` are variables; lowercase names like `parent`, `anna` are predicates or constants by syntactic convention.

For example:

```prolog
grandparent(X, Y) :- parent(X, Z), parent(Z, Y).
```

The rule states that `X` is a grandparent of `Y` if there exists a person `Z` such that `X` is a parent of `Z` and `Z` is a parent of `Y`. Commas between conditions denote conjunction (*AND*). Some logic languages use different symbols for disjunction (*OR*), negation, or arithmetic constraints.

A rule can have multiple conditions in its body. The engine must find a variable assignment that makes all of those conditions true simultaneously. For instance, in the recursive ancestor rule, variable `Z` links two relations: the direct step from `X` to `Z`, followed by the ancestor relation from `Z` to `Y`.

## 3. Transitive relations and transitive closure

A relation (R) is transitive if:

\[
R(x,y) \land R(y,z) \Rightarrow R(x,z)
\]

That is, if `x` is related to `y` and `y` is related to `z`, then `x` is also related to `z`.

An initial direct relation is not necessarily transitive. For example, edges `A -> B` and `B -> C` do not mean the initial edge table already contains the row `A -> C`. The **transitive closure** is the smallest relation containing all direct relations and satisfying transitivity.

For a binary relation (E), the positive transitive closure can be described as:

\[
E^+ = E \cup E^2 \cup E^3 \cup \cdots
\]

where (E^2) consists of pairs connected in two steps, (E^3) consists of pairs connected in three steps, and so on. The reflexive-transitive closure also includes the identity relation:

\[
E^* = I \cup E^+
\]

where (I) contains pairs `(x, x)` for each element in the domain under consideration. The two concepts differ on whether a node is considered reachable from itself via a zero-length path. In business problems, clarify whether empty paths or self-relations are allowed.

### 3.1. Graph path example

Suppose we have a directed edge relation:

```prolog
edge(a, b).
edge(b, c).
edge(c, d).
edge(a, e).
edge(e, d).
```

We define reachability:

```prolog
reachable(X, Y) :- edge(X, Y).
reachable(X, Y) :- edge(X, Z), reachable(Z, Y).
```

The engine can infer `reachable(a, c)`, `reachable(a, d)`, and `reachable(b, d)`. There are two distinct paths from `a` to `d`: via `b, c` or via `e`. Under set-oriented relation semantics, the pair `(a, d)` is a single relational result even though there are multiple proofs.

```mermaid
flowchart LR
    A[a] --> B[b]
    B --> C[c]
    C --> D[d]
    A --> E[e]
    E --> D
```

This graph illustrates why recursive rules are useful: we do not need separate rules for two-, three-, or four-step paths. A single rule describes prepending an edge to a known path.

## 4. How is recursion executed?

A recursive rule does not necessarily mean the program executes conventional function calls. The engine can evaluate rules using several strategies. Two common approaches are **bottom-up** inference from facts and **top-down** inference from queries.

### 4.1. Bottom-up: expanding the fact set to a fixed point

In Datalog, a common evaluation method starts from known facts and repeatedly applies rules to add derived facts.

For the `reachable` relation, we can picture iterations:

1. **First round:** take direct edges as the initial results.
2. **Next round:** join an edge `edge(X, Z)` with a known `reachable(Z, Y)` relation to derive `reachable(X, Y)`.
3. **Subsequent rounds:** keep using new results to extend longer paths.
4. **Fixed point:** stop when a round generates no new `(X, Y)` pairs.

Let (I_0) be the initial fact set and (T_P) be applying the rules of program (P). The process can be written as:

\[
I_{n+1} = I_n \cup T_P(I_n)
\]

When:

\[
I_{n+1} = I_n
\]

a **fixed point** has been reached. No new facts can be derived from the current rules and facts.

In finite Datalog, with no function symbols generating new constants and with a finite constant domain, the number of possible facts is finite. If monotone rules only add facts, bottom-up evaluation terminates at the least fixed point. This forms the semantic basis of many Datalog engines.

### 4.2. Top-down: starting from the goal to prove

In traditional Prolog, the engine typically starts from the query, finds rules with matching heads, and creates subgoals to prove. This is called SLD resolution or top-down inference in Prolog's execution model.

Example query:

```prolog
?- ancestor(anna, dung).
```

The engine tries the base rule `ancestor(X, Y) :- parent(X, Y)`. If no direct relation is found, it tries the recursive rule, finds `Z` such that `parent(anna, Z)`, and continues proving `ancestor(Z, dung)`.

Top-down evaluation is advantageous when answering a small query over a large fact base, because the engine may explore only relevant data. However, with cyclic recursion or unsuitable rule ordering, traditional Prolog can loop infinitely before finding another answer.

### 4.3. Semi-naive evaluation: using only new deltas for further inference

If each bottom-up round re-joins all old facts, the engine can repeat unnecessary work. **Semi-naive evaluation** optimizes the process by tracking the delta—the set of new facts added in the most recent round.

The idea is that in the next round, only combinations involving at least one input from the new delta need to be examined to generate new facts. Old results are still used for lookups, without recomputing every old combination. This approach is especially effective when transitive closures expand across many rounds.

## 5. Why are both a base rule and a recursive rule needed?

A recursive definition needs a stopping point or foundation to start from. In the ancestor relation:

```prolog
ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
```

The base rule states the relation holds at depth one. The recursive rule extends from a known depth to a greater depth. If we delete the base rule:

```prolog
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
```

there is no way to bootstrap an `ancestor` relation from `parent` facts in this program. A recursive definition may reference itself, yet have no basis to produce any results.

When designing rules, ask:

- What is the simplest case of the relation?
- How does the recursive rule reduce a larger problem to a smaller one or append a step?
- Is there a condition guaranteeing inference terminates?
- Are there cases to exclude, such as cycles, self-links, or invalid data?

## 6. Cycles and the risk of infinite loops

Graphs can contain cycles:

```prolog
edge(a, b).
edge(b, c).
edge(c, a).
```

In reachability, a cycle means a node can return to itself through one or more edges. This can be a valid result of the positive transitive closure. However, cycles also introduce looping risks if the engine does not track seen results or if top-down evaluation follows the same goal chain forever.

### 6.1. Finite-set Datalog

In standard Datalog over a finite constant domain without function symbols generating new constants, the number of `reachable(X, Y)` pairs is bounded. When the engine stores results as a set and adds only unseen pairs, cycles do not cause the result set to grow infinitely. Eventually the engine reaches a fixed point.

For example, with three nodes `a`, `b`, `c`, there are at most nine directed pairs `(X, Y)` in the reachability relation. Once every derivable pair has been added, subsequent rounds produce no new results and stop.

### 6.2. Top-down Prolog and goal ordering

In traditional Prolog, a recursive rule can enter a cycle and fail to backtrack in time to find another solution. For example, a reachability query on a cyclic graph can repeat the exact same goal depending on how rules are written and literal order.

Handling techniques include:

- Tracking the current path and avoiding revisiting nodes already in that path when the problem requires simple paths.
- Using tabling/memoization to cache evaluated goals and answers, preventing infinite recomputation in many finite recursive cases.
- Choosing condition order carefully so the engine can constrain the search space.
- Choosing semantics and an engine suited to the problem rather than assuming every logic program automatically terminates.

Tabling helps avoid repeating equivalent goals and handles many forms of left/right recursion better, yet you must still understand engine limits, data domains, and the operations used.

### 6.3. Distinguishing reachability from path enumeration

`reachable(a, d)` asks whether a path exists from `a` to `d`. It does not ask to enumerate every path. If enumerating paths is required, the output must contain sequences of nodes or edges, not just endpoint pairs.

In a graph with cycles, the number of paths can be infinite if arbitrary node repetition is allowed. If only simple paths are wanted, a rule must enforce that no node appears twice in the same path. That is a different problem from transitive closure and is typically significantly more expensive.

## 7. Datalog and Prolog: same rules, different execution models

Datalog and Prolog both use facts, rules, and queries, yet have important differences.

| Aspect | Datalog | Traditional Prolog |
|---|---|---|
| Representation | Facts and logic rules | Facts, rules, and query goals |
| Common strategy | Bottom-up / fixed-point | Top-down / SLD resolution |
| Output | Usually models relations as sets | Can yield variable bindings sequentially via backtracking |
| Term-constructing functions | Standard Datalog usually omits function symbols | Prolog supports terms/function symbols |
| Termination guarantees | Finite, safe, monotone Datalog can reach a finite fixed point | Not automatically guaranteed; depends on rules, data, and search strategy |
| Recursion optimization | Semi-naive evaluation, query planning | Indexing, tabling, goal ordering, and engine-specific optimizations |

Do not equate similar syntax with identical execution semantics. A program may return the same answers on a small dataset while differing in termination, answer order, cycle handling, and performance across engines.

## 8. Recursive SQL: expressing transitive relations with recursive CTEs

Modern SQL in many database systems supports recursive queries via `WITH RECURSIVE`. Exact syntax varies by dialect, yet the concept consists of an *anchor member* and a *recursive member*.

Suppose a table `edge(src, dst)` holds graph edges. The following query computes reachable pairs:

```sql
WITH RECURSIVE reach(src, dst) AS (
    -- Base relation: direct edges
    SELECT src, dst
    FROM edge

    UNION

    -- Recursive relation: append one more edge
    SELECT r.src, e.dst
    FROM reach r
    JOIN edge e ON e.src = r.dst
)
SELECT src, dst
FROM reach
ORDER BY src, dst;
```

The anchor selects direct edges. The recursive member joins current destinations with the next outgoing edge to form longer paths. `UNION` removes duplicate pairs in the recursive result, so with a finite node domain and keeping only the two `(src, dst)` columns, the result set is bounded and iteration can stop when no new pairs appear.

If `UNION ALL` is used, duplicate pairs can continue to be generated, especially when the graph has multiple paths or cycles. The query risks running indefinitely or generating huge volumes of data without cycle detection or depth limits. Some DBMSs provide `CYCLE` syntax or dedicated recursion limits; check the documentation for your specific DBMS.

If `depth` or `path` is added to the recursive rows, two paths to the same destination will differ in those columns, so `UNION` will no longer deduplicate them as the same `(src, dst)` pair. Decide clearly whether you want the reachability relation or path enumeration, and design deduplication keys and cycle controls accordingly.

## 9. Monotonicity and negation in recursive rules

A monotone rule is one where adding input facts leaves previous conclusions valid; the system can only add new conclusions. Transitive closure is a classic example: adding an edge can create new reachability pairs, without invalidating pairs derived from older edges.

Negation complicates the problem. For example, a rule "X has no manager" depends on knowing all currently existing management data. If a new management relation is later added, the earlier conclusion may no longer be true. Therefore, recursive evaluation with negation requires clear semantics.

In Datalog, a common approach is requiring **stratified negation**: a negated relation must be fully determined in a lower stratum, avoiding cyclic negation dependencies within the same stratum. This establishes an evaluation order across strata and yields more stable semantics. Do not add negation to recursive rules assuming the engine always has a single unique interpretation.

## 10. Rule safety and variable range

In Datalog, rules generally must satisfy the safety condition (range restriction). Variables appearing in the head or inside negated conditions must be bounded by positive predicates in the body, according to the language's rules.

For example:

```prolog
reachable(X, Y) :- edge(X, Z), reachable(Z, Y).
```

Variables `X`, `Z`, and `Y` are all anchored to the positive relations `edge` and `reachable`. Conversely, a rule attempting to generate every possible `X` without a data domain or binding condition is unsafe in finite Datalog.

Safety keeps variable domains bounded, prevents generating infinitely many values absent from data, and helps the engine plan evaluation. Some general logic languages allow broader syntax, in which case domains, termination, and executability must be examined separately.

## 11. Testing recursive rules

Testing a recursive rule requires more than simple path cases. For reachability, prepare:

| Case | Data | What to verify |
|---|---|---|
| Direct edge | `a -> b` | Base relation is derived |
| Two-step path | `a -> b -> c` | Recursive rule derives `a -> c` |
| Long path | Many consecutive edges | Depth is not capped at a fixed number of steps |
| Disconnected | Two disjoint graph components | No false paths derived between components |
| Multiple paths | `a -> b -> d` and `a -> c -> d` | Pair `(a,d)` is treated as one relation despite multiple proofs |
| Cycle | `a -> b -> c -> a` | Engine terminates or detects cycles per contract |
| Self-loop | `a -> a` | Rules for self-relations apply cleanly |
| Empty data | No edges | No reachability relations beyond reflexive rules if any |

Beyond outputs, verify:

- **Correctness:** every derived pair has a valid path.
- **Completeness:** every pair with a path per definition is derived.
- **Termination:** rules stop on supported input data and domains.
- **Deduplication:** whether multiple proofs for the same relation are merged or kept separate.
- **Performance:** whether iteration counts, intermediate facts, and memory grow abnormally.
- **Data updates:** when edges are added or deleted, old results update or recompute properly.

A useful testing technique is implementing a simple reference algorithm on small graphs, such as BFS/DFS, and comparing its reachability pair set against the logic engine's results. This checks both correctness and completeness across many controlled test graphs.

## 12. Performance and reading inference results

Transitive closure complexity depends on node count, edge count, graph structure, and how the engine evaluates rules. With (V) nodes, there are at most (V^2) directed reachability pairs if self-pairs are allowed. A dense graph can approach the maximum pair count even when the initial edge count is significantly smaller.

Factors affecting performance include:

- **Indexing:** indexes on join keys like `edge.src` speed up finding next edges; in logic engines, predicate and argument indexing reduces search.
- **Join order:** the order of combining relations affects intermediate tuple counts.
- **Duplicate elimination:** deduplication requires memory or lookup structures, yet prevents repeated inference and controls fixed-point convergence.
- **Semi-naive evaluation:** computes only combinations involving newly derived facts.
- **Tabling:** caches intermediate answers for repeated goals in engines that support it.
- **Partitioning:** graphs or data can be partitioned by domain, though cross-partition edges still require handling.

When evaluating a system, do not measure only query latency on a tiny graph. Measure result counts, evaluation rounds, memory, delta sizes, and sensitivity when adding cycles or multiple paths.

## 13. When should recursive rules be used?

Recursive rules fit problems where relations can span an unknown number of steps:

- Ancestry, reporting hierarchies, dependency chains.
- Paths, connectivity, and reachability in graphs.
- Hierarchical categories, subfolders, and nested groups.
- Software package dependencies or task chains.
- Multi-level inference rules over base facts.

If the step count is fixed and small, explicit joins may be simpler and easier to optimize. If you need to list every path, find shortest paths, or optimize path costs, basic transitive closure is insufficient; use models and algorithms suited to those requirements.

In SQL, recursive CTEs fit certain hierarchical and graph queries. In Datalog, recursive rules are natural for relational reasoning and fixed-point queries. In Prolog, logic rules combined with backtracking or tabling allow querying provable relations. Engine selection depends on data size, query patterns, update needs, and required termination guarantees.

## 14. Checklist for designing transitive rules

1. Which predicate or table represents the initial direct relation?
2. Is the derived relation positive transitive or reflexive-transitive?
3. What is the base rule and how does the recursive rule extend a step?
4. Which intermediate variable links the relation steps?
5. Does the engine use bottom-up, top-down, or another strategy?
6. Does data have a finite domain and are rules guaranteed safe?
7. Does the graph contain cycles; how does the engine handle cycles and termination?
8. Are multiple proof paths for the same pair deduplicated or kept distinct?
9. Are there negations or non-monotone rules requiring stratification?
10. Do you need relation closure or path enumeration, simple paths, or optimal paths?
11. Have you tested direct paths, long paths, disconnected graphs, multiple paths, cycles, and empty data?
12. Is performance measured in result counts, iterations, deltas, and memory?

Recursive rules let you describe a relation in terms of simpler cases of itself. With a base rule, an extension rule, and clear evaluation semantics, the engine can infer transitive relations to a fixed point without the author enumerating step counts upfront. Understanding execution strategies, cycles, safety, and deduplication helps build logic specifications that are both correct and practical on real data.
