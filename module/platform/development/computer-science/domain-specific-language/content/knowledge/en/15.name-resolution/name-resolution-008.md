# Circular References

## 1. What Is a Circular Reference?

During name resolution in a Domain-Specific Language (DSL), a **circular reference** occurs when a declaration depends on itself, directly or through a chain of other declarations.

For example, a configuration DSL has two constants:

~~~text
constant A = B + 1
constant B = A + 1
~~~

To compute `A`, the system needs `B`. To compute `B`, the system needs `A`. There is no starting value to complete the calculation. This is a dependency cycle.

Circular references are not always wrong. Some languages allow two functions to call each other, recursive data types, or modules referencing one another. Those cases can be valid if the language defines clear handling rules. Conversely, a dependency cycle in eagerly evaluated constants, non-terminating type aliases, or initialization configurations can prevent resolution from completing.

The name resolver's task is not simply to reject every cycle. It must:

- Determine which name refers to which declaration.
- Build dependency relationships between declarations.
- Detect cycles.
- Classify cycles according to declaration kind and DSL rules.
- Accept supported forms of recursion.
- Reject invalid cycles with traceable diagnostics.

## 2. Distinguishing Circular References from Forward References and Undefined Names

A name used before its declaration is not necessarily a circular reference. Distinguish:

| Case | Example | Meaning |
|---|---|---|
| Forward reference | `A = B + 1`, followed by declaring `B` | Name is used before its declaration location |
| Undefined name | `A = UNKNOWN + 1` | No matching declaration in scope |
| Direct circular reference | `A = A + 1` | Declaration depends on itself |
| Indirect circular reference | `A = B`, `B = C`, `C = A` | A dependency chain loops back to the start |
| Valid recursion | Two functions calling each other with known signatures | A cycle exists, yet the language permits it |

A forward reference describes only where a name appears in source. A DSL can allow or forbid forward references independently of whether cycles exist.

Example without a cycle:

~~~text
constant A = B + 1
constant B = 10
~~~

If the DSL allows forward references, `A` can evaluate to `11`. If the DSL only allows referencing declarations that have already appeared, `A` fails with a forward-reference error even though the dependency graph is acyclic.

Example with a cycle:

~~~text
constant A = B + 1
constant B = A + 1
~~~

Reordering the two declarations does not resolve a circular dependency. This is a structural issue, not a textual position issue.

## 3. Where Do Circular References Appear in a DSL?

Circular references can appear in many kinds of declarations:

- **Constants and configuration values:** `A` is computed from `B`, while `B` is computed from `A`.
- **Type aliases:** `type A = B` and `type B = A`.
- **Recursive data types:** a record containing a field whose type references the same record.
- **Functions and rules:** two functions or rules calling each other.
- **Modules and packages:** module A imports B, and B imports A.
- **Inheritance and traits:** a type indirectly inherits from itself.
- **Variables and initialization expressions:** an initial value needs a value not yet created.
- **Workflows and resources:** two components need each other to initialize or trigger.

Do not apply one blanket rule to all of them. A cycle in a call graph may be valid recursion; a cycle in a constant initialization graph usually has no finite evaluation without a special mechanism.

## 4. Modeling Dependencies with Graphs

A **dependency graph** is the fundamental tool for analyzing circular references:

- Each node represents a declaration or a unit to resolve.
- A directed edge from A to B means A needs B to complete a specific step.
- A cycle is a directed path starting and ending at the same node.

For example:

~~~text
constant A = B + 1
constant B = C * 2
constant C = 5
~~~

Graph:

~~~text
A ---> B ---> C
~~~

There is no cycle. `C` can be computed first, then `B`, and then `A`.

With:

~~~text
A = B + 1
B = C * 2
C = A - 3
~~~

Graph:

~~~text
   +--------+
   |        v
   A -----> B
   ^        |
   |        v
   +------- C
~~~

There is a cycle `A → B → C → A`. No linear ordering exists where every declaration is always processed after all of its dependencies.

### 4.1 Edge Direction

In this article, an edge `A → B` means A depends on B. Under that convention, topological processing order places B before A.

Some tools construct graphs in the reverse direction, from dependency to dependent. That is not wrong, but it must be stated explicitly because it affects traversal order and how cycles are displayed.

### 4.2 Graphs Can Have Multiple Edge Kinds

One declaration may depend on another for several reasons:

- Needing a type to check a signature.
- Needing a value to compute a constant.
- Needing a module to look up names.
- Needing an object for initialization.
- Needing a rule result to evaluate another rule.

If different dependency kinds follow different rules, label the edges. For instance, references to function signatures can be processed before function bodies, whereas constant value dependencies require actual evaluation.

## 5. Direct and Indirect Circular References

### 5.1 Direct Cycle

~~~text
constant TAX = TAX * 0.1
~~~

The declaration `TAX` references itself. If this is a constant requiring immediate evaluation, there is no initial value to perform the multiplication.

### 5.2 Indirect Cycle

~~~text
constant PRICE = BASE + FEE
constant BASE = PRICE - FEE
constant FEE = 100
~~~

We have:

~~~text
PRICE -> BASE -> PRICE
~~~

`FEE` is not in the cycle. The fact that `FEE` is computable does not make `PRICE` and `BASE` valid.

### 5.3 Multiple Cycles in the Same Program

~~~text
A = B + 1
B = A + 1

C = D * 2
D = C - 1

E = 10
~~~

The graph has two separate cyclic components: `{A, B}` and `{C, D}`. `E` is independent and can still be resolved. A good resolver should report each cycle or circular-dependency group rather than stopping after the first error when the goal is collecting diagnostics.

## 6. Detecting Cycles with DFS

Depth-First Search (DFS) can detect cycles in a directed graph by tracking the state of each node:

- **WHITE / unvisited:** node has not been traversed yet.
- **GRAY / visiting:** node is currently on the active DFS path.
- **BLACK / completed:** node and its dependencies have finished processing.

If DFS from A goes to B, and B points back to a GRAY node currently on the stack, that edge creates a cycle.

### 6.1 General Algorithm

~~~text
visit(node):
    state[node] = GRAY
    push node onto path

    for each dependency in dependencies(node):
        if state[dependency] == WHITE:
            visit(dependency)
        else if state[dependency] == GRAY:
            report cycle from dependency to node

    pop node from path
    state[node] = BLACK
~~~

When encountering a GRAY node, the resolver can use the stack to reconstruct the path causing the cycle. For example:

~~~text
path = [A, B, C]
next dependency = A
~~~

Diagnostics can show:

~~~text
Circular dependency detected:
A -> B -> C -> A
~~~

### 6.2 Why Is a BLACK Node Not a Cycle?

An edge to a BLACK node means that node has already been completely processed in an earlier branch. It is not on the current path, so this edge does not form a new cycle.

Distinguishing GRAY and BLACK is important. Using only a single `visited` flag could cause the algorithm to mistake a dependency shared by multiple declarations for a cycle.

### 6.3 Complexity

With an adjacency list, DFS visits each node and edge a constant number of times:

\[
O(V + E)
\]

Where `V` is the number of declarations and `E` is the number of dependency relationships. This complexity is well suited for most declaration graphs in DSLs.

## 7. Java Example for Cycle Detection

A simple model can store declaration names and dependency lists:

~~~java
enum VisitState {
    WHITE,
    GRAY,
    BLACK
}

final class DependencyGraph {
    private final Map<String, List<String>> edges = new LinkedHashMap<>();

    void addNode(String name) {
        edges.computeIfAbsent(name, ignored -> new ArrayList<>());
    }

    void addDependency(String name, String dependency) {
        addNode(name);
        addNode(dependency);
        edges.get(name).add(dependency);
    }

    Map<String, List<String>> edges() {
        return edges;
    }
}
~~~

DFS can return the first cycle path:

~~~java
final class CycleDetector {
    private final Map<String, VisitState> states = new HashMap<>();
    private final Deque<String> path = new ArrayDeque<>();
    private List<String> cycle;

    Optional<List<String>> findCycle(DependencyGraph graph) {
        for (String node : graph.edges().keySet()) {
            states.put(node, VisitState.WHITE);
        }

        for (String node : graph.edges().keySet()) {
            if (states.get(node) == VisitState.WHITE && visit(node, graph)) {
                return Optional.of(List.copyOf(cycle));
            }
        }
        return Optional.empty();
    }

    private boolean visit(String node, DependencyGraph graph) {
        states.put(node, VisitState.GRAY);
        path.addLast(node);

        for (String dependency : graph.edges().get(node)) {
            VisitState state = states.get(dependency);

            if (state == VisitState.GRAY) {
                cycle = extractCycle(dependency);
                return true;
            }

            if (state == VisitState.WHITE && visit(dependency, graph)) {
                return true;
            }
        }

        path.removeLast();
        states.put(node, VisitState.BLACK);
        return false;
    }

    private List<String> extractCycle(String repeated) {
        List<String> result = new ArrayList<>();
        boolean collecting = false;

        for (String item : path) {
            if (item.equals(repeated)) {
                collecting = true;
            }
            if (collecting) {
                result.add(item);
            }
        }

        result.add(repeated);
        return result;
    }
}
~~~

This is illustrative code for finding the first cycle in a constructed graph. In a real implementation, additional cases must be handled:

- Nodes without edge lists.
- Duplicate edges.
- Multiple cycles.
- Self-referential cycles `A → A`.
- Source locations of each edge.
- Depth or stack limits when inputs are very large.

Do not use string names directly as identifiers if the DSL supports nested scopes or identical names across multiple modules. In that case, nodes should use a unique `SymbolId` while keeping display names separate.

## 8. Detecting Strongly Connected Components (SCC)

Three-color DFS typically finds a single cycle or detects whether a cycle exists. To classify all groups of declarations reachable from one another, **Strongly Connected Components (SCCs)** can be used.

A strongly connected component is a set of nodes where every node has a directed path to every other node in the same set.

For example:

~~~text
A -> B
B -> C
C -> A
C -> D
D -> E
E -> D
~~~

The SCCs:

- `{A, B, C}`
- `{D, E}`

These two groups are two separate cyclic regions. The edge `C → D` connects the two groups without merging them into one SCC because there is no backward path from `D` to `C`.

### 8.1 Tarjan and Kosaraju

Two common algorithms:

- **Tarjan:** uses DFS, discovery index, and low-link values to find SCCs in O(V + E).
- **Kosaraju:** runs DFS on the original graph and the transposed graph, also with O(V + E) complexity.

Once SCCs are computed:

- A component with more than one node definitely contains a cycle.
- A component with a single node still contains a cycle if the node has a self-edge.

SCCs are useful when a compiler wants to report all circular-dependency groups in a single analysis pass rather than stopping at the first cycle.

## 9. Ordering Dependencies with Topological Sort

If the graph is acyclic, a processing order can be found so that every dependency is processed before declarations that depend on it.

With the convention that edge `A → B` means A depends on B, the ordering must place B before A.

For example:

~~~text
A -> B
A -> C
B -> D
C -> D
~~~

One valid order:

~~~text
D, B, C, A
~~~

Or:

~~~text
D, C, B, A
~~~

Multiple valid orderings may exist. What matters is that every dependency precedes its dependents.

### 9.1 Kahn's Algorithm

One sorting method uses indegrees on the reversed graph (dependency → dependent):

1. Compute the number of unprocessed dependencies for each node.
2. Enqueue nodes with `0` remaining dependencies.
3. Dequeue a node and mark it completed.
4. Decrement the remaining dependency count of nodes that depend on it.
5. Enqueue any node whose count reaches `0`.
6. If the number of processed nodes is smaller than total nodes, the remainder contains a cycle.

Complexity is O(V + E) with an appropriate queue.

### 9.2 When Is Topological Sort Useful?

- Computing constants and configuration values.
- Loading modules in dependency order.
- Initializing resources.
- Generating code in declaration order.
- Executing build or workflow steps with dependencies.

Topological sort applies only to relationships requiring linear ordering. A valid recursive group may need to be bundled into a single processing unit or analyzed with a separate mechanism.

## 10. Not Every Cycle Is Invalid

The resolver must understand declaration kinds to decide which cycles are accepted.

### 10.1 Recursive and Mutually Recursive Functions

~~~text
function is_even(n: Integer): Boolean
  if n == 0 then true
  else is_odd(n - 1)

function is_odd(n: Integer): Boolean
  if n == 0 then false
  else is_even(n - 1)
~~~

The two functions depend on each other via calls. If the DSL allows forward declarations or collects signatures before analyzing function bodies, this cycle can be valid.

The resolver needs to distinguish:

- Resolving function names.
- Checking signatures and parameter types.
- Checking function bodies.
- Evaluating or executing calls.

Names and signatures of both functions can be resolved first, and bodies checked afterward. Being able to call each other does not mean the program is guaranteed to terminate; termination is a separate concern.

### 10.2 Recursive Data Types

~~~text
type Node {
  value: Integer
  next: Node?
}
~~~

This is a valid recursive type in many type systems because the `next` field is a nullable reference. A finite data structure can terminate at `null`.

A pure type alias:

~~~text
type A = B
type B = A
~~~

is usually invalid because `A` and `B` merely define each other circularly without producing a concrete structure.

The language must specify which reference kinds permit recursion: records, classes, pointers, references, collections, or function types. One should not assume every type cycle is valid.

### 10.3 Circular Module Imports

~~~text
module A imports B
module B imports A
~~~

Some languages allow circular module imports if loading is phased and needed declarations can be registered first. Some languages forbid them because module initialization would be circularly dependent.

Even when circular imports are allowed, global variable initialization order can still cause errors. Name/signature dependencies must be separated from initial-value dependencies.

### 10.4 Mutually Referencing Rules

In a rule engine, two rules may trigger or reference each other's outputs. This can create repeated evaluation loops. The system needs clear semantics such as:

- Evaluating only a single pass in a fixed order.
- Iterating until reaching a steady state (fixed point).
- Limiting the number of iterations.
- Detecting repeating states.
- Rejecting dependency cycles.

Without a stopping rule, the runtime may run indefinitely.

## 11. Distinguishing Name Resolution Cycles from Execution Cycles

The two cycle kinds are related yet not identical.

A **name resolution cycle** occurs when the resolver cannot determine or complete a declaration because dependencies loop back on each other. For example, aliases `A = B` and `B = A`.

An **execution cycle** occurs when a program repeatedly runs a sequence of calls or a workflow. For example, function `A` calls `B` and `B` calls `A`.

A cycle in a call graph can be valid if there is a termination condition. A cycle in a constant-value computation graph can be invalid because there is no starting value.

Therefore, do not use a single cycle detector and reject every kind of cycle. Build graphs matched to the phase and dependency kind under consideration.

## 12. Cycle-Controlled Name Resolution Process

A DSL resolver can be divided into multiple phases:

### Phase 1: Collect Declarations

Read declarations and create symbol tables for each scope or module. At this step, the resolver records name, symbol kind, source location, and scope.

### Phase 2: Register Signatures

Register signatures of functions, types, rules, or declarations that can be forward-referenced. This allows resolving valid forward references without computing all values immediately.

### Phase 3: Resolve Names

Each identifier is mapped to a `SymbolId`. If no matching name is found, generate an undefined-name diagnostic. If multiple candidates exist, handle ambiguity according to scope and import rules.

### Phase 4: Build Dependency Graph

From resolved references, create labeled edges representing dependency kinds. Do not build the graph solely from name strings before knowing scopes, because the same name can refer to different symbols.

### Phase 5: Classify Cycles

Find self-references, cycles, and SCCs. For each group, determine the declaration kinds and rules permitting recursion.

### Phase 6: Process by Kind

- Constants: usually require an acyclic graph prior to computation.
- Functions: may allow mutual recursion if signatures are already registered.
- Types: allow recursive types according to representation rules.
- Modules: apply import and initialization policies.
- Rules/workflows: use cycle or fixed-point policies if supported.

### Phase 7: Type and Value Checking

After names are bound, check types, scopes, constant values, and semantic constraints.

### Phase 8: Determine Execution or Evaluation Order

For acyclic graphs, topological sort produces processing order. For valid recursive groups, hand off to a specialized mechanism.

~~~text
Source declarations
        |
        v
Collect symbols
        |
        v
Resolve names
        |
        v
Build dependency graph
        |
        v
Detect cycles / SCC
        |
        +---- invalid cycle ---> diagnostics
        |
        +---- allowed recursion
        |          |
        |          v
        |     recursive resolver
        |
        v
Topological order for acyclic dependencies
        |
        v
Type checking / evaluation / initialization
~~~

## 13. Handling Invalid Cycles

When a disallowed cycle is detected, the resolver should report the error early with enough information for the author to fix it.

For example:

~~~text
constant A = B + 1
constant B = C + 1
constant C = A + 1
~~~

Good message:

~~~text
Circular constant dependency:
A -> B -> C -> A

A depends on B at config.dsl:1:13
B depends on C at config.dsl:2:13
C depends on A at config.dsl:3:13
~~~

A message saying only "circular reference" is hard to act on if the program has hundreds of declarations.

### 13.1 Information to Include in Diagnostics

- A stable error code, such as `DSL_CIRCULAR_DEPENDENCY`.
- The declaration kind forming the cycle.
- The cycle path.
- Source locations of each dependency edge.
- Location of the first declaration in the cycle.
- Suggestions on how to break or change dependencies if identifiable.

### 13.2 Choosing the Primary Error Location

You can mark the edge that closes the cycle or the declaration the resolver was processing when detecting the loop. However, the full path should also be provided so users understand the entire related group.

### 13.3 Avoiding Cascading Errors

If `A`, `B`, and `C` all belong to an invalid SCC, marking every symbol as unresolved can create a flood of secondary errors. Emit one primary diagnostic for the SCC and mark member declarations as invalid due to the cycle to suppress unhelpful secondary errors.

## 14. Strategies for Handling Circular Dependencies

### 14.1 Forbidding Cycles and Requiring a DAG

This is a simple strategy for constants, configuration variables, and initialization steps requiring ordering.

Advantages:

- Easy to understand and verify.
- Can use topological sort.
- Results are easily reproducible.

Limitations:

- Does not support mutual recursion or recursive definitions.
- Users may have to split declarations or rewrite models.

### 14.2 Declare First, Define Later

For functions or types, names and signatures can be registered before analyzing bodies:

~~~text
declare function is_even(Integer): Boolean
declare function is_odd(Integer): Boolean

define function is_even(n)
  if n == 0 then true else is_odd(n - 1)

define function is_odd(n)
  if n == 0 then false else is_even(n - 1)
~~~

When the body of `is_even` references `is_odd`, the symbol and signature of `is_odd` already exist. This is a common way to support mutual recursion.

### 14.3 Lazy Evaluation

Instead of computing a value immediately when encountering a declaration, the runtime can defer evaluation until the value is used.

~~~text
lazy constant A = expensive_expression
~~~

Lazy evaluation can avoid computing unneeded values, yet it does not automatically solve all cycles. If `A` needs `B` and `B` needs `A`, the first access can still loop.

The runtime needs to detect an in-progress evaluation state to report circular evaluation or apply defined recursive semantics.

### 14.4 Fixed-Point Semantics

Some rule or data-analysis systems can define cycles by iterating until reaching a fixed point.

For example, a set of relations expands gradually until no new elements are added:

~~~text
repeat
  new_values = evaluate_rules(current_values)
  changed = new_values != current_values
  current_values = new_values
until not changed
~~~

This approach terminates only under suitable conditions, such as a finite value domain and monotonic expansion. Otherwise, an iteration limit or non-convergence detection mechanism is needed.

Do not automatically apply fixed-point semantics to ordinary constants. This is a distinct semantics that must be explicitly declared by the DSL.

### 14.5 Dependency Injection or Separation of Responsibilities

Sometimes a dependency cycle indicates that the declaration model is too tightly coupled:

~~~text
Pricing depends on Tax
Tax depends on Pricing
~~~

Shared data can be extracted or a third abstraction created that both depend on. However, do this only when domain relationships genuinely decompose; do not distort the business model solely to make the graph acyclic.

## 15. Cycles in the Type System

The type resolver must distinguish transparent aliases from structural types referencing themselves.

### 15.1 Circular Aliases Without Base Structure

~~~text
type A = B
type B = C
type C = A
~~~

If an alias merely substitutes a name with another type, this cycle produces no concrete type. The resolver should report an alias cycle error.

### 15.2 Recursive Records

~~~text
type Tree {
  value: Integer
  children: List<Tree>
}
~~~

The `Tree` type references `Tree` through a `List` structure. If the type system supports recursive records, this is a valid definition.

### 15.3 Indirection and Type Size

Some languages require recursive types to pass through a layer of indirection such as a reference, pointer, or collection. The reason may relate to computing type size.

For example, a record directly containing itself by value:

~~~text
type Node {
  next: Node
}
~~~

can have infinite size without indirection. However:

~~~text
type Node {
  next: Node?
}
~~~

can be valid if a nullable reference has a fixed size. Specific rules depend on the DSL's type model.

### 15.4 Recursive Types and Type Checking

The type checker may need to:

- Register type symbols before resolving fields.
- Track types currently being resolved.
- Distinguish permitted cycles through indirection from alias cycles.
- Build a type graph or type constructors.
- Avoid infinite recursion when comparing two recursive types.

When comparing recursive types, an algorithm can record already checked type pairs so it does not repeat the same pair infinitely.

## 16. Cycles in Modules and Initialization

Modules can depend on each other at two different levels:

1. **Compile-time dependency:** needing another module to find types, functions, or declarations.
2. **Initialization dependency:** needing runtime values or states of another module during initialization.

A language may allow compile-time import cycles while forbidding initialization cycles.

For example:

~~~text
module A
  import B
  let a = B.value

module B
  import A
  let value = A.a + 1
~~~

If `A.a` needs `B.value` and `B.value` needs `A.a`, an initialization cycle occurs. The resolver can resolve both names, yet the runtime cannot initialize values in a normal order.

It is necessary to specify:

- In what order are modules loaded?
- Are symbols registered before initialization?
- Are global initializers allowed to reference other modules?
- Is there lazy initialization?
- What error occurs if a value currently being initialized is accessed?

A successful import should not be taken as proof that module initialization is guaranteed to be valid.

## 17. Scope, Shadowing, and Circular References

The name resolver must build the dependency graph after determining the exact symbols. The same name in different scopes can reference different declarations.

For example:

~~~text
let rate = 5

scope {
  let rate = 10
  let total = rate * 2
}
~~~

Inside the inner scope, `total` depends on the local `rate` with value `10`, not the outer `rate`. If the graph used only the string `rate`, the resolver might create wrong dependencies.

### 17.1 Using SymbolId Instead of Display Names

Each collected declaration should have a unique identifier:

~~~text
SymbolId: moduleA.scope1.rate
SymbolId: moduleA.scope2.rate
~~~

Dependency edges point to `SymbolId`. Display names are still kept for generating diagnostics.

### 17.2 Imports and Aliases

If a module imports a name under an alias, the resolver must bind the alias to the original symbol:

~~~text
import pricing.discount as discount_rule
~~~

References to `discount_rule` and `pricing.discount` can both point to the same symbol. Do not create two dependency nodes for the same declaration merely because two access names exist.

### 17.3 Shadowing Does Not Automatically Create a Cycle

An inner declaration with the same name as an outer declaration does not necessarily reference itself. Scoping rules determine which name is selected. Cycles are determined only after name binding completes.

## 18. Re-Resolving When Edits Occur

In an IDE or dynamic configuration system, a user may edit a declaration after the resolver has built the dependency graph.

Original example:

~~~text
A = B + 1
B = 10
~~~

After editing `B`:

~~~text
B = A + 1
~~~

The previous graph had no cycle; the new graph has `A ↔ B`.

If the system supports incremental resolution, it must determine:

- Which nodes are affected when a declaration changes.
- Which old dependency edges need removal.
- Which new dependencies need addition.
- Which SCCs need recomputation.
- Which cached results must be invalidated.
- Which old diagnostics need removal or updating.

A simple approach rebuilds the entire graph when a file changes. For large projects, updates can be scoped to dependent regions, provided stale edges are not left behind to trigger false errors.

## 19. Testing Circular References

Graph algorithms and the semantics of each declaration kind should be tested separately.

### 19.1 Basic Graph Cases

| Graph | Expected Result |
|---|---|
| `A → B`, `B` has no dependencies | No cycle |
| `A → A` | Direct cycle |
| `A → B`, `B → A` | Two-node cycle |
| `A → B → C → A` | Multi-node cycle |
| `A → B`, `C → B` | No cycle merely from sharing a dependency |
| `A → B → C`, `D → E` | Two independent branches, no cycle |
| Two separate SCCs | Each group detected accurately |

### 19.2 Testing Classification by Declaration Kind

- Self-referential constants must be rejected if there is no recursive semantics.
- Two mutually dependent constants must be detected.
- Mutually calling functions are accepted if the DSL supports mutual recursion.
- Circular type aliases must be rejected if aliases are transparent.
- Valid recursive records must be accepted per type system rules.
- Circular module imports and circular module initializations must be distinguished.

### 19.3 Testing Diagnostics

Verify:

- Cycle path is accurate.
- All edges have source locations.
- Displayed names match their scopes.
- One SCC does not generate a flood of confusing secondary errors.
- Diagnostics remain stable when traversal order changes.

### 19.4 Scale Testing

For large graphs, check:

- Cycle detection time.
- Memory of adjacency lists and stacks.
- Whether deep graphs overflow a recursive DFS stack.
- Whether duplicate dependencies create unnecessary work.

If graphs can reach tens of thousands of nodes in depth, consider iterative DFS or input size limits.

## 20. Common Mistakes

### Rejecting All Cycles

This can rule out valid mutual recursion or recursive types.

**Remedy:** classify edges and declaration kinds; clearly define permitted recursion kinds.

### Checking Only Whether Names Appear Before or After

Forward references are not synonymous with circular references. Reordering declarations cannot fix a true cycle.

**Remedy:** build the dependency graph from resolved symbols.

### Using Text Names as Nodes

Two scopes can have the same name yet be two distinct symbols.

**Remedy:** use unique `SymbolId`s and preserve source locations.

### Using Only a Single `visited` Flag

A node visited from another branch might be mistaken for a cycle.

**Remedy:** use `WHITE`/`GRAY`/`BLACK` states or an SCC algorithm.

### Detecting Cycles Too Late

If waiting until evaluating each value to detect a cycle, errors are hard to trace and can cause infinite recursion.

**Remedy:** analyze the dependency graph before computing declarations that require ordering.

### Confusing Call Cycles with Constant Cycles

Mutually calling functions can be valid; mutually computed constants usually lack a starting point.

**Remedy:** build separate dependency graphs per semantic kind or label edges.

### Reporting Errors Without Paths

Generic messages do not help users know which declarations to fix.

**Remedy:** report the cycle, locations of references, and dependency kind.

## 21. Design Process for Supporting Circular References

When building a name resolver for a DSL, you can perform:

1. **Identify declaration kinds:** constants, functions, types, modules, rules, or configurations.
2. **Define recursion policies:** which kinds are forbidden, which are allowed, and under what conditions.
3. **Collect symbols:** create `SymbolId`s and scopes before analyzing dependencies.
4. **Resolve names:** bind each identifier to the exact symbol.
5. **Record dependencies:** create edges with kinds and source spans.
6. **Analyze the graph:** use DFS, SCCs, or topological sort as appropriate.
7. **Classify cycles:** separate invalid cycles from supported recursion.
8. **Process in phases:** register signatures, resolve bodies, compute values, or initialize.
9. **Generate diagnostics:** state path, locations, and remedies.
10. **Test:** cover direct cycles, indirect cycles, multiple SCCs, scopes, and declaration kinds.

For small DSLs, DFS may suffice. For large compilers or configurations needing to report multiple error groups, SCCs and labeled graphs are more useful.

## 22. Comprehensive Example

Suppose a DSL has three declaration kinds: constants, functions, and types:

~~~text
constant BASE_PRICE = TAXED_PRICE - TAX
constant TAXED_PRICE = BASE_PRICE + TAX
constant TAX = 100

function is_even(n: Integer): Boolean
  if n == 0 then true else is_odd(n - 1)

function is_odd(n: Integer): Boolean
  if n == 0 then false else is_even(n - 1)

type Tree {
  value: Integer
  children: List<Tree>
}
~~~

The resolver needs to handle them differently:

- `BASE_PRICE` and `TAXED_PRICE` form a constant cycle, which must be reported as an error if constants must be computed immediately.
- `TAX` is not in the cycle and can be resolved independently.
- `is_even` and `is_odd` call each other; this can be valid if signatures are pre-registered and mutual recursion is supported.
- `Tree` is a recursive type; this can be valid because the `List` structure introduces indirection per type-system rules.

This example shows that a single program can simultaneously contain valid and invalid cycles. Analyzing by declaration kind helps the resolver make more accurate decisions.

## 23. Self-Check Questions

1. Distinguish forward references, undefined names, and circular references.
2. What does a dependency graph represent, and how can an edge `A → B` be interpreted?
3. Distinguish direct cycles and indirect cycles.
4. How does DFS use `WHITE`, `GRAY`, and `BLACK` states to detect cycles?
5. Why are SCCs useful when multiple circular-dependency groups need to be reported?
6. At which phase of a resolver can topological sort be used?
7. Why can mutual recursion between functions be valid?
8. Distinguish an alias type cycle from a recursive record.
9. Why does an import cycle differ from an initialization cycle?
10. Why should a dependency graph use `SymbolId` instead of text names?
11. Does lazy evaluation automatically solve all circular dependencies?
12. When can fixed-point evaluation be an appropriate semantics?
13. What information should a good diagnostic for a circular reference contain?
14. How do you re-resolve dependencies when a declaration changes?

Circular references must be analyzed by dependency kind and processing phase. When the resolver binds the right symbols, builds directed graphs, detects cycles, and applies clear recursion policies, a DSL can support valid forms of recursion while rejecting unresolvable dependency cycles.
