# Hierarchies, decision trees, and expression trees

A tree is a special graph structure used to represent hierarchical relationships and how an object is formed from smaller components. In a rooted tree, every node (except the root) has a unique parent node; a node can have multiple child nodes. This structure fits directory systems, organizational charts, hierarchical catalogs, decision trees, and syntax trees of mathematical expressions.

These three seemingly different applications share one idea: a node represents an object or state; edges represent parent–child relationships, choices, or component structure. When reading the meaning of each node and edge accurately, one can follow a path from the root to a leaf to understand a hierarchy, make a decision, or evaluate an expression.

## 1. Trees and basic terminology

### 1.1. Undirected trees

A tree is a connected undirected graph with no cycles. For a tree with \(n\) vertices:

\[
|E|=n-1.
\]

Between any two vertices of a tree there is a unique simple path. If two different simple paths existed between the same pair of vertices, their union would contain a cycle; if the graph were disconnected, it would not be a tree.

### 1.2. Rooted trees

In many applications, one vertex is chosen as the **root**. Then edges are interpreted according to parent-to-child relationships:

- **Root node:** the starting node, with no parent.
- **Parent node:** the node directly above another node.
- **Child node:** a node directly below another node.
- **Sibling nodes:** nodes with the same parent.
- **Leaf node:** a node with no children.
- **Internal node:** a node with at least one child.
- **Ancestor:** a node lying on the path from the root to another node.
- **Descendant:** a node lying in the subtree of another node.

Every non-root node has a unique parent. A node can have 0, 1, or more children, depending on the tree type.

### 1.3. Depth and height

The **depth** of a node is the number of edges on the path from the root to that node. The root has depth 0.

The **height** of a node is the number of edges on the longest path from that node to a leaf belonging to its subtree. Under this convention, leaves have height 0. The height of the tree is the height of the root.

Some texts use the convention of counting nodes instead of edges; when comparing formulas, one must check the convention being used.

### 1.4. Subtrees and forests

The subtree at node \(v\) consists of \(v\) and all of its descendants, along with the associated edges.

A **forest** is a graph with no cycles, which may consist of multiple connected components. Each component of a forest is a tree. If a system has multiple independent roots, it can be modeled as a forest or by adding a dummy root to obtain a rooted tree.

## 2. Why are trees suitable for hierarchical models?

### 2.1. Characteristics of hierarchical relationships

A hierarchical relationship typically has the following characteristics:

- There is one top-level object or several root objects.
- Each child object belongs to one direct parent.
- One parent can manage multiple children.
- The relationship does not form loops.
- The path from the root to a node indicates the node's position in the system.

This is precisely the structure of a rooted tree.

### 2.2. Example: directory system

A directory system can be represented as a tree:

~~~text
/
├── home
│   ├── an
│   │   ├── notes.txt
│   │   └── projects
│   └── binh
└── system
    ├── config
    └── logs
~~~

The root / is the top-level directory. home and system are children of the root. The file notes.txt is a child of the an directory.

The path from the root to notes.txt represents the hierarchical path:

\[
/\rightarrow home\rightarrow an\rightarrow notes.txt.
\]

### 2.3. Example: organizational chart

In a simple organizational chart:

- The root is the director.
- Department heads are direct children.
- Employees are descendants at lower levels.

The path from the root to an employee represents the chain of management. If an employee has two independent direct managers, the structure is no longer a pure tree; a directed acyclic graph (DAG) or another relational model is needed.

### 2.4. Example: classification catalog

A product catalog can be organized as:

\[
\text{Products}
\rightarrow
\begin{cases}
\text{Electronics}\\
\text{Home Appliances}\\
\text{Office Supplies}
\end{cases}
\]

The Electronics branch can be further divided into Computers, Phones, and Accessories. Trees help find parent groups, child groups, classification paths, and all products within a branch.

If a product is placed under multiple parent categories, a tree model may no longer be appropriate. A DAG or multi-relation model can be used to avoid duplicating the same entity.

## 3. Representing hierarchical trees

### 3.1. Child lists

A common representation is storing a list of child nodes for each node:

~~~python
tree = {
    "root": ["A", "B"],
    "A": ["C", "D"],
    "B": ["E"],
    "C": [],
    "D": [],
    "E": []
}
~~~

Here root has two children A and B; A has two children C and D; B has child E.

### 3.2. Storing the parent of each node

If finding the parent node is frequently needed, a mapping can be stored:

~~~python
parent = {
    "A": "root",
    "B": "root",
    "C": "A",
    "D": "A",
    "E": "B"
}
~~~

The root either does not appear in the parent mapping or is assigned None. For a valid tree, every non-root node has only one parent.

### 3.3. Nodes and child references

Trees can be represented directly using node objects:

~~~python
class Node:
    def __init__(self, value, children=None):
        self.value = value
        self.children = children or []
~~~

A node holds its value and a list of child nodes. This approach is convenient when recursive traversal or updating a branch is needed.

### 3.4. Choosing a representation

| Representation | Suitable when | Points to note |
|---|---|---|
| Adjacency list or child list | Tree has varying number of children | Easy to traverse all children |
| Parent array | Parent or ancestor queries are needed | Nodes need to be indexed/encoded |
| Nodes with child references | Structure is manipulated recursively | May require managing memory and references |
| Indexed array | Nearly complete binary tree or heap representation | Some slots may be left empty |

## 4. Counting properties in trees

### 4.1. Number of edges

For a tree with \(n\) nodes:

\[
|E|=n-1.
\]

If a structure claimed to be a tree has fewer than \(n-1\) edges, it is disconnected; if it has more than \(n-1\) edges, it has a cycle, under the assumption of a finite simple undirected graph.

### 4.2. Sum of degrees

In an undirected graph:

\[
\sum_{v\in V}\deg(v)=2|E|.
\]

For a tree with \(n\) nodes:

\[
\sum_{v\in V}\deg(v)=2(n-1).
\]

Each edge contributes 1 to the degree of its two endpoints.

### 4.3. Full \(m\)-ary trees

A full \(m\)-ary tree is a rooted tree in which every internal node has exactly \(m\) children. If \(I\) is the number of internal nodes and \(L\) is the number of leaves, then:

\[
\boxed{L=(m-1)I+1.}
\]

Proof by counting edges in two ways:

- Each internal node has \(m\) edges connecting to children, so there are \(mI\) edges.
- The total number of nodes is \(I+L\), so the number of edges is \(I+L-1\).

It follows that:

\[
mI=I+L-1
\quad\Longrightarrow\quad
L=(m-1)I+1.
\]

For a full binary tree, \(m=2\), so:

\[
L=I+1.
\]

### 4.4. Full binary trees and perfect binary trees

Two terms to distinguish:

- **Full binary tree:** each node has 0 or exactly 2 children.
- **Perfect binary tree:** every internal node has exactly 2 children and all leaves lie at the same depth.

In a perfect binary tree of height \(h\) measured in edges:

\[
|V|=2^{h+1}-1,\qquad L=2^h.
\]

One should not use the perfect-tree formulas for every binary tree.

## 5. Decision trees

### 5.1. Idea

A decision tree represents a sequence of questions or tests. At each internal node, the system tests a condition; the outgoing branch depends on the outcome; leaf nodes contain final decisions.

A decision tree typically has:

- **Test node:** the condition or attribute being examined.
- **Branch:** a possible outcome of the test.
- **Leaf node:** a conclusion, action, or classification label.
- **Path:** a sequence of conditions leading from the root to an outcome.

### 5.2. Example of classifying integers

We want to classify an integer \(x\) into three groups:

- Negative if \(x<0\).
- Small if \(0\leq x<10\).
- Large if \(x\geq10\).

Decision tree:

~~~mermaid
flowchart TD
    A["x < 0?"] -->|Có| B["Âm"]
    A -->|Không| C["x < 10?"]
    C -->|Có| D["Nhỏ"]
    C -->|Không| E["Lớn"]
~~~

Each input follows a unique branch and ends at a leaf.

### 5.3. Conditions along a path

A path from the root to a leaf is the logical AND of all conditions along that path.

For example, the path to the Small leaf has the condition:

\[
(x\geq0)\land(x<10).
\]

The path to the Negative leaf has condition \(x<0\); the path to the Large leaf has condition \(x\geq10\).

If a decision tree is designed properly, the paths to leaves must cover the input domain and must not send a specific input to two different outcomes.

### 5.4. Multi-way decision trees

A test does not necessarily have only two outcomes. For example, testing a character can give three branches:

- Is a letter.
- Is a digit.
- Is another character.

Then the node has three branches. General decision trees are not required to be binary trees.

### 5.5. Decision trees for business workflows

A request approval workflow can test:

1. Does the application have all required fields?
2. Does the sender have permission to perform the action?
3. Is the requested amount within the limit?
4. Is additional approval needed?

Each answer leads to a branch. Leaves can be Approve, Reject, or Escalate for approval.

When modeling, one must ensure every valid case and exception has a path. If there is an unhandled situation, the tree is missing branches or the specification is incomplete.

## 6. Correctness and quality of decision trees

### 6.1. Covering the input domain

The branches of a node must completely describe all possible outcomes. For a binary test \(P\), the two branches are usually:

\[
P,\qquad \neg P.
\]

They cover the entire domain and do not overlap.

If numeric intervals are used, boundary equalities must be checked. For instance, \(x<10\) and \(x>10\) omit \(x=10\); \(x\leq10\) and \(x\geq10\) overlap at 10.

### 6.2. Determinism

For a given input, each test node must select a unique branch. If two branches can both be selected or no branch is selected, the tree's behavior is not well-defined.

### 6.3. Correct conclusions at leaves

Each leaf must have a conclusion appropriate for every input reaching that leaf. This can be proved by:

1. Writing the path condition.
2. Combining the conditions to describe the domain of the leaf.
3. Proving every input in that domain satisfies the conclusion attached to the leaf.

### 6.4. Depth and number of tests

The depth of a leaf is the number of tests along the path from the root to the leaf. If each test has the same cost, a longer path requires more tests.

Common criteria:

- **Maximum depth:** worst-case number of tests.
- **Average depth:** expected number of tests according to the input distribution.
- **Weighted cost:** total cost of tests along a path.

A balanced tree can reduce maximum depth, yet an unbalanced tree may still be reasonable if certain cases occur more frequently and need to be handled quickly.

### 6.5. Example of test ordering

Suppose test A costs 1 unit and occurs in 90% of cases, while test B costs 5 units and is needed in only one branch. Placing A first can reduce average cost if it helps rule out many cases early.

One cannot conclude which tree is better merely by looking at node counts. Input probabilities and the cost of each test must be considered.

## 7. Decision trees in data classification

### 7.1. Attributes and thresholds

In classification problems, each node can test an attribute:

\[
x_j\leq c,
\]

where \(x_j\) is a feature and \(c\) is a threshold.

For example, a simple classification model might examine the number of failed login attempts, account age, or transaction amount. Each branch restricts the data domain; leaves contain predicted labels.

### 7.2. Splitting data

At each node, data is split into groups according to the test outcome. A useful split usually makes the subgroups more homogeneous in labels.

Some common criteria in machine learning:

- Entropy.
- Information gain.
- Gini impurity.

These criteria help choose attributes and thresholds, yet do not replace evaluating quality on data not used for training.

### 7.3. Overfitting

If a tree is too deep, it can memorize specific details of the training data and predict poorly on new data. This is overfitting.

Some ways to control it:

- Limiting depth.
- Requiring a minimum number of samples at a node.
- Pruning the tree.
- Evaluating on an independent test set.

### 7.4. Decision trees are not synonymous with search trees

Both have nodes and branches, yet their goals differ:

- Decision trees describe tests and conclusions.
- Search trees describe states and actions that can lead to other states.

In some problems, a search tree may use decisions to generate branches, yet the two concepts should not be equated.

## 8. Mathematical expression trees

### 8.1. Expressions as a tree structure

A mathematical expression can be represented by a tree in which:

- Leaf nodes hold constants or variables.
- Internal nodes hold operators.
- Children of an operator are its operands.

Example:

\[
a+b\cdot(c-d)
\]

has the expression tree:

~~~text
        +
       / \
      a   *
         / \
        b   -
           / \
          c   d
~~~

Node + is the root. Node * is the right child of +; node - is the right child of *. The tree structure shows that multiplication is performed before addition, while subtraction is inside parentheses.

### 8.2. Operators with different numbers of operands

In an expression tree:

- Binary operators such as \(+\), \(-\), \(\times\), \(/\) usually have two children.
- Unary operators such as negation \(-x\) have one child.
- Functions can have one or more arguments; a function node has a number of children corresponding to the number of arguments.

Therefore, a general expression tree is not necessarily a binary tree. However, binary trees are very common when expressions contain only binary operators.

### 8.3. Precedence and associativity

Textual expressions must follow precedence rules:

- Parentheses are processed first.
- Multiplication and division usually take precedence over addition and subtraction.
- Operators at the same precedence level usually have left- or right-associativity rules depending on the operator.

Example:

\[
a-b-c
\]

is usually interpreted as:

\[
(a-b)-c,
\]

not \(a-(b-c)\). These two expression trees are different and can yield different results.

### 8.4. Syntax trees and expression trees

An Abstract Syntax Tree (AST) represents the syntactic structure of a program or expression, usually omitting symbols unnecessary for meaning such as redundant parentheses or delimiters.

For example, the expression:

\[
(a+b)\times c
\]

can be represented by a multiplication node at the root with two children being an addition node and variable \(c\). ASTs are an important structure in compilers, parsers, and code analysis tools.

## 9. Traversing expression trees

For binary trees, three basic traversal orders produce different orderings.

### 9.1. Preorder traversal

Order:

1. Visit the root node.
2. Traverse the left subtree.
3. Traverse the right subtree.

For the tree \(a+(b\cdot(c-d))\), the preorder sequence is:

~~~text
+ a * b - c d
~~~

This is a prefix expression.

### 9.2. Inorder traversal

Order:

1. Traverse the left subtree.
2. Visit the root node.
3. Traverse the right subtree.

For a binary operator tree, inorder produces infix notation. For the tree under consideration, a parenthesized form preserving the structure is:

~~~text
a + b * (c - d)
~~~

However, if parentheses are omitted improperly, the printed expression can change structure. When outputting an expression, parentheses must be added according to precedence and associativity; a simple safe way is to put parentheses around every operator node.

### 9.3. Postorder traversal

Order:

1. Traverse the left subtree.
2. Traverse the right subtree.
3. Visit the root node.

For the tree above, the postorder sequence is:

~~~text
a b c d - * +
~~~

This is a postfix expression, which can be evaluated using a stack without parentheses.

### 9.4. Comparing the three orders

| Traversal | Order | Expression form |
|---|---|---|
| Preorder | Root, left, right | Prefix |
| Inorder | Left, root, right | Infix |
| Postorder | Left, right, root | Postfix |

Each traversal processes every node exactly once, so the time is \(O(n)\) for a tree with \(n\) nodes.

## 10. Evaluating expressions using trees

### 10.1. Recursive evaluation rule

To evaluate an expression tree:

1. If the node is a leaf holding a constant, return that value.
2. If the node is an operator, recursively evaluate the subtrees.
3. Apply the operator to the results of the subtrees.

For node \(+\):

\[
\operatorname{eval}(+(L,R))
=\operatorname{eval}(L)+\operatorname{eval}(R).
\]

For a multiplication node:

\[
\operatorname{eval}(\times(L,R))
=\operatorname{eval}(L)\cdot\operatorname{eval}(R).
\]

### 10.2. Example

Consider:

\[
3+4\cdot(8-2).
\]

Evaluate from the child nodes:

\[
8-2=6,
\]

\[
4\cdot6=24,
\]

\[
3+24=27.
\]

The expression tree preserves the exact order of operations without having to re-parse the string at each step.

### 10.3. Python implementation

~~~python
class Expr:
    def __init__(self, value, left=None, right=None):
        self.value = value
        self.left = left
        self.right = right


def evaluate(node):
    if node.left is None and node.right is None:
        return node.value

    a = evaluate(node.left)
    b = evaluate(node.right)

    if node.value == "+":
        return a + b
    if node.value == "-":
        return a - b
    if node.value == "*":
        return a * b
    if node.value == "/":
        if b == 0:
            raise ZeroDivisionError("division by zero")
        return a / b

    raise ValueError("unsupported operator")


tree = Expr(
    "+",
    Expr(3),
    Expr("*", Expr(4), Expr("-", Expr(8), Expr(2)))
)

print(evaluate(tree))  # 27
~~~

The example above illustrates binary operators. A general evaluator needs to check node structure, operand types, child count, division by zero, and supported operations.

### 10.4. Complexity

If each node is processed once and each operation costs \(O(1)\), evaluating a tree with \(n\) nodes requires:

\[
T(n)=O(n).
\]

Recursion uses a stack of maximum depth equal to the tree height \(h\), so auxiliary memory is \(O(h)\). For a balanced tree, \(h=O(\log n)\); for a skewed tree, \(h=O(n)\).

## 11. Converting expressions between forms

### 11.1. From tree to postfix

Postorder traversal produces a postfix expression. For example:

\[
(3+4)\times2
\]

has postfix form:

~~~text
3 4 + 2 *
~~~

### 11.2. Evaluating postfix using a stack

Read each token from left to right:

- If it is an operand, push onto the stack.
- If it is a binary operator, pop the top two operands, perform the operation, and push the result.
- At the end, the stack must have exactly one value.

Example:

~~~text
3 4 + 2 *
~~~

Trace:

1. Push 3, push 4.
2. Encounter +: pop 4 and 3, compute 7, push 7.
3. Push 2.
4. Encounter *: pop 2 and 7, compute 14, push 14.

Evaluation time is \(O(n)\) in the number of tokens and maximum stack memory is \(O(n)\).

### 11.3. From tree to prefix

Preorder traversal produces a prefix expression. For example:

\[
(3+4)\times2
\]

has prefix form:

~~~text
* + 3 4 2
~~~

### 11.4. Safe infix output

When outputting infix form from a tree, the simplest way is to add parentheses around every operator node:

\[
((3+4)\times2).
\]

This is an unambiguous representation. If unnecessary parentheses are to be omitted, the printer must consider:

- Precedence of child and parent operators.
- Left child or right child position.
- Associativity of operators.
- Non-associative operators such as subtraction or division.

Example:

\[
a-(b-c)
\]

cannot be written as \(a-b-c\), because the latter is normally parsed as \((a-b)-c\).

## 12. Parsing expressions into trees

### 12.1. From string to structure

A string such as:

~~~text
a + b * (c - d)
~~~

needs to be tokenized, recognizing parentheses and precedence, and then built into an expression tree.

The process usually consists of:

1. **Lexing:** splitting the string into tokens such as variable names, numbers, operators, and parentheses.
2. **Parsing:** applying a grammar to determine nested structure.
3. **AST construction:** creating nodes for operands and operators.
4. **Semantic checking:** checking types, argument counts, and semantic constraints.

### 12.2. A simple grammar

An expression grammar can separate precedence levels:

~~~text
Expr   -> Expr + Term | Expr - Term | Term
Term   -> Term * Atom | Term / Atom | Atom
Atom   -> NUMBER | NAME | ( Expr )
~~~

In this grammar, multiplication and division are at the Term level, so they are grouped before addition and subtraction at the Expr level. Practical grammars may be rewritten to avoid left recursion depending on the parser.

### 12.3. Why do we need an AST?

An AST helps:

- Check expressions without re-processing strings.
- Optimize expressions.
- Evaluate or generate code.
- Detect syntax errors and type errors.
- Analyze dependencies among operands.

Compilers usually convert source code into an AST or another intermediate representation before generating machine code.

## 13. Trees and graphs are not always interchangeable

### 13.1. A unique parent

In a rooted tree, every non-root node has a unique parent. If an object has multiple parents, the structure may need a DAG.

For example, a library shared by multiple applications may have multiple parent nodes in a dependency graph. Duplicating the library into multiple tree nodes can lose its shared identity.

### 13.2. No cycles

Trees have no cycles. If a system has circular references, such as two objects pointing to each other, a pure tree model cannot represent it as-is.

### 13.3. Expression trees and expression DAGs

In an expression tree, each occurrence of a subexpression usually has its own node. If the same subexpression is used multiple times, we can share that node using a DAG (Directed Acyclic Graph).

Example:

\[
(a+b)\times(a+b)
\]

can be a tree with two copies of the \(a+b\) node, or a DAG sharing one addition node for both inputs of the multiplication.

A DAG saves memory and can avoid recomputing subexpressions, yet requires handling a node having multiple parents. If true circular dependencies exist, a DAG is no longer suitable either; a general graph and cycle-handling mechanism must be used.

## 14. Traversing hierarchical trees

### 14.1. Depth-first traversal

DFS goes deep along one branch before backtracking. For a tree with ordered children, we can visit in:

- Preorder: the node before its subtrees.
- Postorder: the node after its subtrees.

Preorder is suitable for copying structure or displaying paths from parent to child. Postorder is suitable when children need to be processed before the parent, such as computing total directory size.

### 14.2. Breadth-first traversal

BFS visits nodes level by level from the root:

~~~python
from collections import deque

def breadth_first(root):
    if root is None:
        return

    queue = deque([root])
    while queue:
        node = queue.popleft()
        print(node.value)
        for child in node.children:
            queue.append(child)
~~~

BFS is useful when needing to find the node closest to the root satisfying a condition or displaying a tree level by level.

### 14.3. Traversal complexity

For a tree with \(n\) nodes:

- DFS visits each node and edge a constant number of times: \(O(n)\).
- BFS also visits each node and edge a constant number of times: \(O(n)\).
- Auxiliary memory for DFS is usually \(O(h)\) for the recursion stack, excluding the tree structure.
- BFS may require \(O(w)\), where \(w\) is the maximum number of nodes at one level; in the worst case this can be \(O(n)\).

## 15. Proving properties via structural induction

### 15.1. Idea

Trees are built from a base case and a rule for creating new nodes. Therefore, we can prove properties using structural induction:

1. Prove the property holds for the empty tree or leaf nodes.
2. Assume the property holds for the subtrees.
3. Prove the property still holds when creating a parent node from those subtrees.

### 15.2. Example: number of edges equals number of nodes minus one

Consider a rooted tree constructed by a root node connected to \(k\) subtrees \(T_1,\ldots,T_k\). Let \(n_i\) be the number of nodes of \(T_i\).

By the induction hypothesis, each subtree has \(n_i-1\) edges. The new tree has:

- One root node.
- A total of \(\sum_i n_i\) nodes from the subtrees.
- Total edges inside subtrees equal to \(\sum_i(n_i-1)\).
- Plus \(k\) edges connecting the root to the root of each non-empty subtree.

Number of nodes:

\[
n=1+\sum_{i=1}^{k}n_i.
\]

Number of edges:

\[
\sum_{i=1}^{k}(n_i-1)+k
=\sum_{i=1}^{k}n_i
=n-1.
\]

The one-node tree case also holds because it has 0 edges. Thus the property holds for every finite tree constructed according to the rule.

### 15.3. Example: expression evaluation always returns a value

For an arithmetic expression grammar consisting of constants and binary operators:

- Base case: a constant has a well-defined value.
- Structural step: if two child expressions have well-defined values and the operation is defined on those two values, the parent node also has a well-defined value.

Therefore, every expression validly constructed according to the grammar has a value, assuming no invalid operations such as division by zero occur.

## 16. Choosing trees for practical problems

| Question | Suitable model | Reason |
|---|---|---|
| Which level does an object belong to and who manages it? | Rooted tree | Each node has one parent |
| Which directory does a file lie in? | Directory tree | Nested containment relation |
| Which decisions lead to which outcomes? | Decision tree | Test nodes, outcome branches, conclusion leaves |
| How is an expression grouped by operators? | Expression tree | Operator nodes have operand children |
| Is one component shared by multiple other components? | DAG or graph | A node can have multiple parents |
| Are there multiple independent hierarchies? | Forest or tree with dummy root | Multiple roots |
| Are there circular relationships? | General graph | Trees do not represent cycles |

Before choosing a tree, confirm that the relationship is truly hierarchical and has no multiple parents or cycles.

## 17. Common mistakes

- **Confusing trees with arbitrary connected graphs:** a connected graph with cycles is not yet a tree.
- **Allowing a node to have two parents in a rooted tree:** this breaks the tree hierarchy property; consider a DAG.
- **Confusing depth with height:** depth is measured downward from the root; height is measured from a node to the farthest leaf.
- **Using perfect binary tree formulas for all binary trees:** counting formulas depend on the exact tree type.
- **Failing to define branch meanings in a decision tree:** unclear conditions can miss or overlap inputs.
- **Ignoring boundary cases in comparisons:** conditions \(x<10\) and \(x>10\) omit \(x=10\).
- **Omitting parentheses when outputting expressions:** can alter operator precedence or associativity.
- **Swapping the order of two operands:** subtraction and division are not commutative.
- **Evaluating an operator before computing subtrees:** operand values must be obtained before applying the operator.
- **Assuming a balanced decision tree is always best:** input distribution and test costs must be considered.
- **Not checking division by zero or data types:** a syntactically valid tree does not guarantee valid operations.
- **Ignoring shared nodes:** if multiple expressions reference the same node, the structure may be a DAG rather than a tree.

## 18. Self-check

1. By what two properties is an undirected tree defined?
2. In a rooted tree, how many parents does each non-root node have?
3. Distinguish the depth and height of a node.
4. Why are file directory systems usually modeled as trees?
5. What types of nodes and edges does a decision tree consist of?
6. How is the condition along a path from the root to a leaf interpreted?
7. Why must the branches of a test cover the input domain?
8. What do expression trees use leaf nodes and internal nodes to represent?
9. Which expression forms do preorder, inorder, and postorder produce?
10. Why cannot the expression \(a-(b-c)\) be arbitrarily written as \(a-b-c\)?
11. How much time does evaluating an expression tree with \(n\) nodes take if each operation has constant cost?
12. When should a DAG be used instead of a tree?

**Suggested answers:**

1. A connected graph with no cycles.
2. Exactly one parent.
3. Depth counts edges from the root to the node; height counts edges on the longest path from the node to a leaf.
4. Because each file or directory has one direct parent directory and the containment relation forms an acyclic hierarchy.
5. Internal nodes contain tests, branches represent outcomes, and leaves contain decisions.
6. As the logical AND of all conditions along the path.
7. So that every input has a processing path; at the same time, overlapping branches must be avoided if decisions must be unique.
8. Leaves hold constants/variables; internal nodes hold operators or functions.
9. Preorder produces prefix, inorder produces infix, and postorder produces postfix.
10. Because subtraction is not associative; the two parenthesizations can yield different results.
11. \(O(n)\), because each node is processed once.
12. When a subcomponent is shared by multiple parent nodes and needs to represent shared identity or avoid redundant computation.

## 19. Connections to subsequent topics

Trees provide a natural structure for modeling hierarchies, decision processes, and expressions. Rooted trees express parent–child relations; decision trees turn sequences of conditions into paths to conclusions; expression trees preserve operator and operand structure for analysis or evaluation.

In implementation, DFS, BFS, structural induction, and recursive evaluation are core tools. Check the single-parent property, acyclicity, branch coverage, and operator precedence. If data has multiple parents or needs node sharing, consider a DAG; if circular relationships exist, a general graph is more appropriate.
