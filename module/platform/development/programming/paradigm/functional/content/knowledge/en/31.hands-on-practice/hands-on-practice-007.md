# Traversing Expression Trees with Recursion, Pattern Matching, and Folds

A mathematical expression like `(2 + x) * (-3)` is more than a character string. We can represent it as an **Abstract Syntax Tree (AST)**, where each node describes an operation and child branches hold sub-expressions. Once the structure is data, we can write multiple functions to **evaluate, render, count nodes, measure depth, find variables, or simplify** without ever mutating the tree.

This hands-on exercise belongs to the **Hands-on Practice** chapter of the **FUNCTIONAL_PROGRAMMING** module. We connect three key techniques:

1. **Structural recursion:** processing the tree according to the shape of each node.
2. **Pattern matching:** identifying which variant the current node belongs to and extracting typed data.
3. **Folding (*catamorphism*):** separating tree traversal from processing logic so the same traversal serves multiple purposes.

Examples use **Java 17** with `sealed interface`, `record`, and **pattern matching for `instanceof`**. *Pattern matching for `switch` was not yet finalized without preview in Java 17*, so runnable Java 17 examples use `if (expr instanceof ...)` rather than pattern `switch` from newer Java versions.

Every computation in the example core **does not mutate the AST**, never reads a clock, and performs no I/O; variable environments are passed explicitly. When evaluating integer expressions, we use `Math.addExact`, `Math.multiplyExact`, and `Math.negateExact` to avoid silently ignoring `long` overflow.

## 1. Objectives and Completion Criteria

After this exercise, you should be able to:

- Model an AST containing constant, variable, addition, multiplication, and negation nodes.
- Construct trees from nested records and read parent–child relationships accurately.
- Write recursive functions using `instanceof` to **evaluate** and **render**.
- Distinguish **preorder**, **inorder**, and **postorder** traversals, as well as traversal-order impacts.
- Build `foldExpr` with a **typed algebra** instead of duplicating traversal logic.
- Reuse `foldExpr` to evaluate, print expressions, count nodes, measure depth, and collect free variables.
- Simplify trees by returning a **new AST**, keeping the input tree intact.
- Identify which rewrite rules are safe and which break under missing-variable errors or overflow.
- Write tests confirming concrete outputs, immutability, and equivalence between implementations.
- Explain complexity, call stack limits, and when iterative traversal with an explicit stack is warranted.

**Minimum deliverable:** a runnable Java 17 program taking `(2 + x) * (-3)` with environment `x = 4`, outputting `-18`, fully parenthesized representation, **6 nodes**, **depth 3**, and free-variable set `{x}`.

## 2. Viewing Expressions as Recursive Data

We define the mathematical grammar:

~~~text
Expr ::= Num(value)
       | Var(name)
       | Add(Expr, Expr)
       | Mul(Expr, Expr)
       | Neg(Expr)
~~~

Each branch corresponds to a node kind:

| Node | Meaning | Child Expressions |
| --- | --- | --- |
| `Num(2)` | Integer constant `2` | 0 |
| `Var("x")` | Reference to variable `x` | 0 |
| `Add(a,b)` | Sum of two expressions | 2 |
| `Mul(a,b)` | Product of two expressions | 2 |
| `Neg(e)` | Negation of an expression | 1 |

This is an **algebraic data type (ADT)**: an `Expr` value is **one of five variants**, and several variants recursively hold other `Expr` values.

This grammar **excludes** division, variable assignment, loops, and print statements. We extend it selectively in the exercises rather than assuming those operations exist automatically.

### Why Not Store Nodes as `Object[]`?

A structure like `Object[] {"add", left, right}` can easily produce nodes with wrong argument counts or types that the compiler misses. Named records and a `sealed interface` ensure **each variant has the right shape at the type level**.

## 3. Visualizing the Tree Before Coding

For:

\[
E=(2+x)\times(-3)
\]

the AST is:

~~~text
                   Mul
                 /     \
               Add     Neg
              /   \      \
           Num(2) Var(x) Num(3)
~~~

Root is `Mul`. Left branch is `Add(Num(2),Var(x))`. Right branch is `Neg(Num(3))`.

- Evaluating with `x=4`: `(2+4)*(-3)=-18`.
- Preorder traversal (*node first*): `Mul, Add, Num(2), Var(x), Neg, Num(3)`.
- Postorder traversal (*children first*): `Num(2), Var(x), Add, Num(3), Neg, Mul`.
- There are `6` nodes counting **occurrences** in the expression.
- Depth counting **nodes on the longest root-to-leaf path** is `3`.

**Note:** an **inorder** traversal on a tree containing unary operators like `Neg` requires a custom operator-placement convention, lacking the single obvious order of pure binary addition/multiplication trees.

## 4. Declaring `Expr` with Sealed Interfaces and Records

The snippet below is the core of the exercise. Records are declared **inside the interface** so they can be referenced as `Expr.Num`, `Expr.Add`, etc.

~~~java
import java.util.Objects;

sealed interface Expr permits
    Expr.Num, Expr.Var, Expr.Add, Expr.Mul, Expr.Neg {

    record Num(long value) implements Expr {}

    record Var(String name) implements Expr {
        public Var {
            Objects.requireNonNull(name, "name");
            if (name.isBlank()) {
                throw new IllegalArgumentException(
                    "variable name must not be blank"
                );
            }
        }
    }

    record Add(Expr left, Expr right) implements Expr {
        public Add {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    record Mul(Expr left, Expr right) implements Expr {
        public Mul {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    record Neg(Expr inner) implements Expr {
        public Neg {
            Objects.requireNonNull(inner, "inner");
        }
    }
}
~~~

### Why Is This Model Safer?

1. **Sealed:** only classes listed in `permits` may directly implement `Expr` under Java rules.
2. **Record:** components are explicit; records provide value-based `equals`/`hashCode`.
3. **Compact constructors:** reject null children or blank variable names at node construction.
4. **Immutability:** no setters; nodes hold only records/`String`/primitives with no mutable internal state to change accidentally.
5. **Typed recursion:** the compiler knows `left`, `right`, and `inner` are always `Expr`, requiring no casts from `Object`.

These records **do not guarantee every tree is finite** if someone switches to mutable/circular objects in another model; with these immutable records and constructors, ordinary construction yields finite trees whenever construction terminates.

### Constructing a Tree

~~~java
Expr expression = new Expr.Mul(
    new Expr.Add(
        new Expr.Num(2),
        new Expr.Var("x")
    ),
    new Expr.Neg(new Expr.Num(3))
);
~~~

Do not confuse **an AST** with an evaluated calculation: this snippet merely **constructs data**, without computing `2+x` or looking up `x`. That makes it easy to pass the exact same expression to multiple interpreters.

## 5. Structural Recursion: Dispatching by Node Kind

A typical recursive function has two parts:

- **Leaf cases** like `Num` and `Var`: return a result directly.
- **Internal node cases** like `Add`, `Mul`, and `Neg`: recurse on child trees and combine results.

Diagram:

~~~text
evaluate(Add(a,b), env)
        │
        ├─ evaluate(a, env) → left
        ├─ evaluate(b, env) → right
        └─ addExact(left, right)
                    │
                    ▼
                  result
~~~

We can write **one function per goal**: evaluating, printing, counting, collecting variable names. The drawback is that these functions repeat **the exact same traversal structure**. Folding factors that traversal logic into one place.

First, write at least one direct recursive function to grasp the mechanics; learning folds before mastering recursion often turns generic abstractions into hard-to-debug code.

## 6. Pattern Matching for `instanceof` in Java 17

Java 17 supports:

~~~java
if (expr instanceof Expr.Num number) {
    return number.value();
}
~~~

Once the pattern matches, `number` has type `Expr.Num` within that branch's scope. No need to write:

~~~java
if (expr instanceof Expr.Num) {
    Expr.Num number = (Expr.Num) expr;
    return number.value();
}
~~~

Pattern matching here combines **type checking** and **typed variable binding**.

### Java Version Constraints

Do not write the following and claim it runs on Java 17 without preview flags:

~~~java
// Illustrates newer Java syntax; DO NOT use in
// standard Java 17 exercises:
//
// return switch (expr) {
//     case Expr.Num n -> n.value();
//     case Expr.Neg n -> -evaluate(n.inner(), env);
//     // ...
// };
~~~

**Pattern matching for switch** became standard in Java 21; in Java 17 it was still preview. Thus we use `if (expr instanceof ...)` chains so examples compile cleanly with standard Java 17 `javac`.

## 7. Writing a Direct Recursive Evaluator

The variable environment is an immutable/read-only `Map<String,Long>`. The function accepts both **AST** and **environment**:

~~~java
import java.util.Map;
import java.util.Objects;

static long evaluate(
    Expr expr,
    Map<String, Long> environment
) {
    Objects.requireNonNull(expr, "expr");
    Objects.requireNonNull(environment, "environment");

    if (expr instanceof Expr.Num n) {
        return n.value();
    }

    if (expr instanceof Expr.Var v) {
        Long value = environment.get(v.name());
        if (value == null) {
            throw new IllegalArgumentException(
                "unknown variable: " + v.name()
            );
        }
        return value;
    }

    if (expr instanceof Expr.Add a) {
        long left = evaluate(a.left(), environment);
        long right = evaluate(a.right(), environment);
        return Math.addExact(left, right);
    }

    if (expr instanceof Expr.Mul m) {
        long left = evaluate(m.left(), environment);
        long right = evaluate(m.right(), environment);
        return Math.multiplyExact(left, right);
    }

    if (expr instanceof Expr.Neg n) {
        long value = evaluate(n.inner(), environment);
        return Math.negateExact(value);
    }

    throw new IllegalStateException(
        "unhandled expression subtype"
    );
}
~~~

**Code scope note:** this is a `static` method inside a class such as `ExpressionLab`, not a top-level statement in a Java file.

With:

~~~java
long result = evaluate(
    expression,
    Map.of("x", 4L)
);
System.out.println(result); // -18
~~~

### Evaluation Order Is Explicitly Fixed

For `Add` and `Mul`, we evaluate **the left branch before the right branch**, then combine:

~~~java
long left = evaluate(node.left(), environment);
long right = evaluate(node.right(), environment);
~~~

Even though addition and multiplication are mathematically commutative, **which error appears first** can differ. If the left branch references a missing variable and the right branch overflows, evaluation order dictates which exception is observed.

## 8. Explicitly Defining Evaluation Error Contracts

In the example:

| Case | Behavior |
| --- | --- |
| `Num(-5)` | Returns `-5` |
| `Var("x")` with `x=4` | Returns `4` |
| `Var("missing")` unbound | `IllegalArgumentException` |
| `Add(Num(Long.MAX_VALUE),Num(1))` | `ArithmeticException` |
| `Mul(Num(Long.MAX_VALUE),Num(2))` | `ArithmeticException` |
| `Neg(Num(Long.MIN_VALUE))` | `ArithmeticException` |
| Null `expr` or `environment` | `NullPointerException` |

This function **is not an evaluator for real numbers or arbitrary-precision integers**. Java `long` has a finite range and exact operations throw on overflow.

Another design option is returning `Result<Long,EvaluationError>` with variants `UnknownVariable`, `Overflow`, and `InvalidOperation`. That models **errors as data**, optional beyond the minimal exercise.

Never catch every `RuntimeException` and return 0: **an un-evaluatable expression** is completely different from **an expression equal to 0**.

## 9. Using Recursion to Render Expressions

Formatting the AST as a string is another interpretation:

~~~java
static String render(Expr expr) {
    if (expr instanceof Expr.Num n) {
        return Long.toString(n.value());
    }
    if (expr instanceof Expr.Var v) {
        return v.name();
    }
    if (expr instanceof Expr.Add a) {
        return "(" +
            render(a.left()) + " + " +
            render(a.right()) + ")";
    }
    if (expr instanceof Expr.Mul m) {
        return "(" +
            render(m.left()) + " * " +
            render(m.right()) + ")";
    }
    if (expr instanceof Expr.Neg n) {
        return "(-" + render(n.inner()) + ")";
    }
    throw new IllegalStateException("unhandled expression");
}
~~~

~~~java
System.out.println(render(expression));
// ((2 + x) * (-3))
~~~

Using **full parenthesization** keeps output unambiguous; it is not optimized for operator precedence or conciseness. Cleaner printing requires precedence, associativity, and negative-number rules—a great **pretty-printing** extension exercise.

### Different Interpretations, Same AST

`evaluate(expression, env)` returns `long`; `render(expression)` returns `String`. Both inspect **the exact same five node kinds**, differing only in how each node is handled. This is exactly where a general **fold** eliminates repeated traversal boilerplate.

## 10. Preorder, Inorder, and Postorder

For ordinary binary trees:

- **Preorder (NLR):** visit *node*, then *left*, then *right*.
- **Inorder (LNR):** visit *left*, then *node*, then *right*.
- **Postorder (LRN):** visit *left*, then *right*, then *node*.

Our AST also includes `Neg` as a **unary operator**. We define:

- Preorder: emit `Neg` before its subtree.
- Postorder: emit `Neg` after its subtree.
- Inorder for `Neg` needs a chosen placement; we **emit `Neg` before its subtree** to mimic prefix negation.

Preorder example:

~~~text
Mul → Add → Num(2) → Var(x) → Neg → Num(3)
~~~

Postorder example:

~~~text
Num(2) → Var(x) → Add → Num(3) → Neg → Mul
~~~

Most recursive arithmetic evaluations follow **compute children first, then handle parent**, aligning closely with **postorder**. Still, when combining operations that can fail or have side effects, **order** remains part of the contract.

## 11. Mini-Practice: Collecting Labels in Preorder

We use a mutable list **scoped strictly to the call** to record labels, then return an immutable snapshot:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<String> preorder(Expr expr) {
    List<String> labels = new ArrayList<>();
    visitPreorder(expr, labels);
    return List.copyOf(labels);
}

private static void visitPreorder(
    Expr expr,
    List<String> out
) {
    out.add(label(expr));

    if (expr instanceof Expr.Add a) {
        visitPreorder(a.left(), out);
        visitPreorder(a.right(), out);
    } else if (expr instanceof Expr.Mul m) {
        visitPreorder(m.left(), out);
        visitPreorder(m.right(), out);
    } else if (expr instanceof Expr.Neg n) {
        visitPreorder(n.inner(), out);
    }
}

private static String label(Expr expr) {
    if (expr instanceof Expr.Num n) {
        return "num:" + n.value();
    }
    if (expr instanceof Expr.Var v) {
        return "var:" + v.name();
    }
    if (expr instanceof Expr.Add) {
        return "add";
    }
    if (expr instanceof Expr.Mul) {
        return "mul";
    }
    if (expr instanceof Expr.Neg) {
        return "neg";
    }
    throw new IllegalStateException("unknown expression");
}
~~~

On the sample tree, expected output:

~~~text
[mul, add, num:2, var:x, neg, num:3]
~~~

**A local mutable list does not mechanically violate functional thinking.** The list is created per call and never shared externally until wrapped in `List.copyOf`. The AST stays untouched and callers receive an immutable list. This is an acceptable implementation trade-off when the main goal is **an easily reasoned traversal result**.

## 12. Postorder and the Meaning of Evaluation

Move recording the label to **after** traversing children:

~~~java
static List<String> postorder(Expr expr) {
    List<String> labels = new ArrayList<>();
    visitPostorder(expr, labels);
    return List.copyOf(labels);
}

private static void visitPostorder(
    Expr expr,
    List<String> out
) {
    if (expr instanceof Expr.Add a) {
        visitPostorder(a.left(), out);
        visitPostorder(a.right(), out);
    } else if (expr instanceof Expr.Mul m) {
        visitPostorder(m.left(), out);
        visitPostorder(m.right(), out);
    } else if (expr instanceof Expr.Neg n) {
        visitPostorder(n.inner(), out);
    }

    out.add(label(expr));
}
~~~

Output on the sample tree:

~~~text
[num:2, var:x, add, num:3, neg, mul]
~~~

Here `label` and `ArrayList` come from the previous section; this is an **extension within the same class**.

Why is postorder natural for evaluating trees? To compute `Add(a,b)`, you need the values of `a` and `b`. Thus **child results must arrive before combining at the parent**. That is also the principle behind the structural fold we build next.

### Inorder in Expression Trees

For `a+b`, inorder produces `a, add, b`; yet joining tokens without parentheses misrepresents nested addition/multiplication. For example, `Mul(Add(a,b),c)` must print `(a+b)*c`, not `a+b*c`. Therefore **inorder is a traversal sequence**, not automatically a semantically faithful pretty-printer.

## 13. Counting Nodes and Computing Depth Recursively

Two shape metrics:

~~~java
static int countNodes(Expr expr) {
    if (expr instanceof Expr.Num ||
        expr instanceof Expr.Var) {
        return 1;
    }
    if (expr instanceof Expr.Add a) {
        return Math.addExact(
            1,
            Math.addExact(
                countNodes(a.left()),
                countNodes(a.right())
            )
        );
    }
    if (expr instanceof Expr.Mul m) {
        return Math.addExact(
            1,
            Math.addExact(
                countNodes(m.left()),
                countNodes(m.right())
            )
        );
    }
    if (expr instanceof Expr.Neg n) {
        return Math.addExact(1, countNodes(n.inner()));
    }
    throw new IllegalStateException("unknown expression");
}

static int depth(Expr expr) {
    if (expr instanceof Expr.Num ||
        expr instanceof Expr.Var) {
        return 1;
    }
    if (expr instanceof Expr.Add a) {
        return 1 + Math.max(
            depth(a.left()), depth(a.right())
        );
    }
    if (expr instanceof Expr.Mul m) {
        return 1 + Math.max(
            depth(m.left()), depth(m.right())
        );
    }
    if (expr instanceof Expr.Neg n) {
        return 1 + depth(n.inner());
    }
    throw new IllegalStateException("unknown expression");
}
~~~

For `(2+x)*(-3)`:

~~~java
System.out.println(countNodes(expression)); // 6
System.out.println(depth(expression));      // 3
~~~

**Depth convention:** leaves have depth `1`, and a parent has depth `1 + max(child depths)`. Some references define height by **edge count** so leaves have height `0`; if using that convention, state it explicitly and update tests rather than calling the other convention a bug.

### Recognizing Duplicated Structure

`countNodes` and `depth` both inspect all five node kinds, recurse on children, and **vary only the combining formula**. Adding `Div` or `Pow` forces editing multiple functions. We want an abstraction capturing **how each node kind is handled** while keeping traversal shared.

## 14. From Recursion to Fold: "Replacing Constructors with Handlers"

Given:

~~~java
new Expr.Add(left, right)
~~~

after folding both subtrees we obtain two `R` values:

~~~text
fold(left)  ──► R_left
fold(right) ──► R_right
                      │
                      ▼
            algebra.add(R_left, R_right)
                      │
                      ▼
                     R
~~~

Similarly:

~~~text
Num(value)      → algebra.literal(value)
Var(name)       → algebra.variable(name)
Neg(inner)      → algebra.negate(fold(inner))
Add(left,right) → algebra.add(fold(left),fold(right))
Mul(left,right) → algebra.multiply(fold(left),fold(right))
~~~

We need just one **algebra** (a set of handlers for the five constructors) and one recursive **`foldExpr`**.

If `R = Long`, the algebra **evaluates expressions**. If `R = String`, it **renders expressions**. If `R = Integer`, it **counts nodes or measures depth**. If `R = Expr`, it **produces a transformed tree**.

### Connection to Functors and Catamorphisms

In functional language theory, recursive tree structures are described via a *base functor*, and a **catamorphism** replaces node constructors with matching combining operations. We do not need higher-kinded types in Java 17 to apply the core idea: **"replace constructors with an algebra's functions"** is a concrete expression of tree folding.

A fold is not merely a loop or a synonym for `reduce` on lists. It expresses the **structural recursion scheme of the entire data type**.

## 15. Declaring `Algebra<R>`

~~~java
interface Algebra<R> {
    R literal(long value);

    R variable(String name);

    R add(R left, R right);

    R multiply(R left, R right);

    R negate(R inner);
}
~~~

Here:

- `literal` receives `Num`'s payload.
- `variable` receives `Var`'s payload.
- `add` receives the **already-folded results** of both children, not the raw `Expr` children.
- `multiply` likewise receives two `R` results.
- `negate` receives the folded result of one child.

This contract has **multiple abstract methods**, so it is not a single-abstract-method (SAM) functional interface. In Java, using an anonymous or named implementation class is completely natural; do not cram everything into `Function<Object,Object>` just to look "functional."

### One Type `R` for Every Child Result

If `R=String`, every node yields a `String`. If `R=Long`, every node yields a `Long`. This is a **uniform fold** combining already-traversed values at each step.

For algorithms needing **original child trees** or **unevaluated subtrees**, this algebra alone may not suffice; we discuss those limits under conditional branches, variable scopes, and errors.

## 16. Writing One Shared `foldExpr`

~~~java
import java.util.Objects;

static <R> R foldExpr(
    Expr expr,
    Algebra<R> algebra
) {
    Objects.requireNonNull(expr, "expr");
    Objects.requireNonNull(algebra, "algebra");

    if (expr instanceof Expr.Num n) {
        return algebra.literal(n.value());
    }

    if (expr instanceof Expr.Var v) {
        return algebra.variable(v.name());
    }

    if (expr instanceof Expr.Add a) {
        R left = foldExpr(a.left(), algebra);
        R right = foldExpr(a.right(), algebra);
        return algebra.add(left, right);
    }

    if (expr instanceof Expr.Mul m) {
        R left = foldExpr(m.left(), algebra);
        R right = foldExpr(m.right(), algebra);
        return algebra.multiply(left, right);
    }

    if (expr instanceof Expr.Neg n) {
        R inner = foldExpr(n.inner(), algebra);
        return algebra.negate(inner);
    }

    throw new IllegalStateException(
        "unhandled expression subtype"
    );
}
~~~

This function:

1. Dispatches on the node via Java 17 pattern matching.
2. For leaves, calls the matching leaf handler.
3. For internal nodes, recurses with **`foldExpr` itself** on children.
4. Calls the node handler with computed child results.
5. Knows nothing in advance about whether `R` is a number, string, set, AST, or function.

### Fold Combines in Postorder

`algebra.add(left,right)` runs only **after** `left` and `right` are computed. It is a **bottom-up traversal**. Java evaluates calls deterministically, and here left is explicitly evaluated before right, so an exception on the left prevents processing the right.

**Important limitation:** when `R` is an eager value (like `Long`), this fold evaluates **both children** of a binary node before invoking `algebra.add`/`multiply`. It does not automatically provide laziness or short-circuiting.

## 17. Using Fold to Evaluate

An algebra with `R = Long`:

~~~java
import java.util.Map;
import java.util.Objects;

static long evaluateWithFold(
    Expr expr,
    Map<String, Long> environment
) {
    Objects.requireNonNull(environment, "environment");

    Algebra<Long> evaluator = new Algebra<>() {
        public Long literal(long value) {
            return value;
        }

        public Long variable(String name) {
            Long value = environment.get(name);
            if (value == null) {
                throw new IllegalArgumentException(
                    "unknown variable: " + name
                );
            }
            return value;
        }

        public Long add(Long left, Long right) {
            return Math.addExact(left, right);
        }

        public Long multiply(Long left, Long right) {
            return Math.multiplyExact(left, right);
        }

        public Long negate(Long inner) {
            return Math.negateExact(inner);
        }
    };

    return foldExpr(expr, evaluator);
}
~~~

Output:

~~~java
System.out.println(
    evaluateWithFold(expression, Map.of("x", 4L))
); // -18
~~~

The point is not minimizing line count on the first interpreter—an anonymous class can be slightly longer than a direct recursive method. **The payoff is reusing one structural traversal across many tasks**, with each algebra expressing only its node policy.

### Is It "Pure"?

When `environment` is stable (e.g., immutable `Map.of`) and the algebra only computes numbers, identical inputs return identical results or errors without reading or mutating external state. If a caller passes a `HashMap` and mutates it concurrently during evaluation, **`Map` itself guarantees neither immutability nor thread safety**. Pass immutable snapshots or enforce non-mutation during the call.

## 18. Using Fold to Render Without Writing Another Traversal

~~~java
static String renderWithFold(Expr expr) {
    Algebra<String> printer = new Algebra<>() {
        public String literal(long value) {
            return Long.toString(value);
        }

        public String variable(String name) {
            return name;
        }

        public String add(String left, String right) {
            return "(" + left + " + " + right + ")";
        }

        public String multiply(String left, String right) {
            return "(" + left + " * " + right + ")";
        }

        public String negate(String inner) {
            return "(-" + inner + ")";
        }
    };

    return foldExpr(expr, printer);
}
~~~

~~~java
System.out.println(renderWithFold(expression));
// ((2 + x) * (-3))
~~~

`foldExpr` does not change at all. Only `Algebra<R>` changes from `Long` arithmetic to `String` formatting. This directly demonstrates **separating traversal mechanics from interpretation semantics**.

### Avoid Equating Render with Parse

`renderWithFold` guarantees output matching the chosen parenthesization convention, not that an arbitrary parser can parse it back. If you later build a matching parser, a round-trip law can verify:

\[
\operatorname{parse}(\operatorname{render}(e))
\simeq e
\]

up to a defined AST equivalence, accounting for variable names, unary minus, precedence, and associativity.

## 19. Same Fold for Node Count and Depth

Both return `Integer`, yet use different algebras.

Node count:

~~~java
static int countNodesWithFold(Expr expr) {
    Algebra<Integer> count = new Algebra<>() {
        public Integer literal(long value) {
            return 1;
        }
        public Integer variable(String name) {
            return 1;
        }
        public Integer add(Integer left, Integer right) {
            return Math.addExact(1, Math.addExact(left, right));
        }
        public Integer multiply(Integer left, Integer right) {
            return Math.addExact(1, Math.addExact(left, right));
        }
        public Integer negate(Integer inner) {
            return Math.addExact(1, inner);
        }
    };

    return foldExpr(expr, count);
}
~~~

Depth:

~~~java
static int depthWithFold(Expr expr) {
    Algebra<Integer> depth = new Algebra<>() {
        public Integer literal(long value) {
            return 1;
        }
        public Integer variable(String name) {
            return 1;
        }
        public Integer add(Integer left, Integer right) {
            return 1 + Math.max(left, right);
        }
        public Integer multiply(Integer left, Integer right) {
            return 1 + Math.max(left, right);
        }
        public Integer negate(Integer inner) {
            return 1 + inner;
        }
    };

    return foldExpr(expr, depth);
}
~~~

Result on the sample tree:

~~~java
System.out.println(countNodesWithFold(expression)); // 6
System.out.println(depthWithFold(expression));      // 3
~~~

**Intent cannot be deduced from the result type alone.** Both have `R=Integer`, yet differ in **algebra**: counting sums nodes, depth takes `max`. Naming `countNodesWithFold` and `depthWithFold` remains essential despite the generic abstraction.

## 20. Collecting Referenced Variables Is Also a Fold

A useful task in compilers and rule checkers is **collecting all variable names referenced by an expression**:

~~~java
import java.util.HashSet;
import java.util.Set;

static Set<String> unionImmutable(
    Set<String> first,
    Set<String> second
) {
    Set<String> merged = new HashSet<>(first);
    merged.addAll(second);
    return Set.copyOf(merged);
}

static Set<String> referencedVariables(Expr expr) {
    Algebra<Set<String>> collect = new Algebra<>() {
        public Set<String> literal(long value) {
            return Set.of();
        }
        public Set<String> variable(String name) {
            return Set.of(name);
        }
        public Set<String> add(
            Set<String> left,
            Set<String> right
        ) {
            return unionImmutable(left, right);
        }
        public Set<String> multiply(
            Set<String> left,
            Set<String> right
        ) {
            return unionImmutable(left, right);
        }
        public Set<String> negate(Set<String> inner) {
            return inner;
        }
    };

    return foldExpr(expr, collect);
}
~~~

On the sample tree:

~~~java
System.out.println(referencedVariables(expression).contains("x"));
// true
System.out.println(referencedVariables(expression).size());
// 1
~~~

A `Set` keeps only **distinct** names: if `x` appears three times, the result is `{"x"}`. Never assert iteration order when printing an unordered `Set`. If readable ordering is needed for display, sort at presentation time:

~~~java
System.out.println(
    new java.util.TreeSet<>(
        referencedVariables(expression)
    )
);
// [x]
~~~

### "Free Variables" vs. "Referenced Variables"

In our current language **there are no variable declarations or bindings**, so every referenced variable is a free variable. If `Let("x", value, body)` is added later, you must distinguish **variables appearing** from **free variables unbound in scope**; simple set union does not handle shadowing or scope.

### Mutation Still Used, Yet Isolated

`unionImmutable` uses a **local** mutable `HashSet` to merge efficiently at each step, then returns a `Set.copyOf` snapshot. It mutates neither the AST nor any caller-provided set. Because each step copies child sets, total cost can exceed linear time on skewed trees with many variables; do not claim every algebra is `O(n)` merely because `foldExpr` visits each node once.

## 21. Fold Can Return a Function Instead of an Evaluated Value

In `evaluateWithFold`, `R=Long` computes the result **immediately during the fold**. Yet `R` can be:

\[
R = Map<String,Long>\rightarrow Long
\]

Each node is interpreted as **a function taking an environment and returning a value**. This "compiles" the AST into a Java function reusable across many environments without rebuilding the tree:

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;

static Function<Map<String, Long>, Long>
buildEvaluator(Expr expr) {

    Algebra<Function<Map<String, Long>, Long>> alg =
        new Algebra<>() {

        public Function<Map<String, Long>, Long>
        literal(long value) {
            return env -> value;
        }

        public Function<Map<String, Long>, Long>
        variable(String name) {
            return env -> {
                Long value = env.get(name);
                if (value == null) {
                    throw new IllegalArgumentException(
                        "unknown variable: " + name
                    );
                }
                return value;
            };
        }

        public Function<Map<String, Long>, Long> add(
            Function<Map<String, Long>, Long> left,
            Function<Map<String, Long>, Long> right
        ) {
            return env -> Math.addExact(
                left.apply(env),
                right.apply(env)
            );
        }

        public Function<Map<String, Long>, Long> multiply(
            Function<Map<String, Long>, Long> left,
            Function<Map<String, Long>, Long> right
        ) {
            return env -> Math.multiplyExact(
                left.apply(env),
                right.apply(env)
            );
        }

        public Function<Map<String, Long>, Long> negate(
            Function<Map<String, Long>, Long> inner
        ) {
            return env -> Math.negateExact(inner.apply(env));
        }
    };

    Function<Map<String, Long>, Long> evaluator =
        foldExpr(expr, alg);

    return env -> evaluator.apply(
        Objects.requireNonNull(env, "environment")
    );
}
~~~

~~~java
var evaluator = buildEvaluator(expression);
System.out.println(evaluator.apply(Map.of("x", 4L))); // -18
System.out.println(evaluator.apply(Map.of("x", 5L))); // -21
~~~

`buildEvaluator` does not emit bytecode or machine code; it **constructs a tree of Java functions** from the AST. The returned function can be invoked repeatedly with different environments.

**Conceptual payoff:** the fold walks the structure, while whether you get a **final value** or a **function awaiting more input** depends on `R`. That is classic FP: turning computation into composable function values.

**Memory caveat:** the constructed function retains closures corresponding to AST nodes; do not assume it is always cheaper than recursive evaluation. Moreover, passed environments must not mutate concurrently during execution.

## 22. Using `R = Expr` to Simplify Trees

A fold can also return **a new expression**. We want to apply semantics-preserving simplifications:

\[
0+x \rightarrow x,\qquad x+0\rightarrow x
\]

\[
1\times x \rightarrow x,\qquad x\times1\rightarrow x
\]

And when both children are constants, perform **constant folding** whenever the operation does not overflow `long`.

~~~java
static Expr simplify(Expr expr) {
    Algebra<Expr> rewrite = new Algebra<>() {
        public Expr literal(long value) {
            return new Expr.Num(value);
        }

        public Expr variable(String name) {
            return new Expr.Var(name);
        }

        public Expr add(Expr left, Expr right) {
            if (left instanceof Expr.Num n &&
                n.value() == 0L) {
                return right;
            }
            if (right instanceof Expr.Num n &&
                n.value() == 0L) {
                return left;
            }
            if (left instanceof Expr.Num a &&
                right instanceof Expr.Num b) {
                try {
                    return new Expr.Num(
                        Math.addExact(a.value(), b.value())
                    );
                } catch (ArithmeticException overflow) {
                    return new Expr.Add(left, right);
                }
            }
            return new Expr.Add(left, right);
        }

        public Expr multiply(Expr left, Expr right) {
            if (left instanceof Expr.Num n &&
                n.value() == 1L) {
                return right;
            }
            if (right instanceof Expr.Num n &&
                n.value() == 1L) {
                return left;
            }
            if (left instanceof Expr.Num a &&
                right instanceof Expr.Num b) {
                try {
                    return new Expr.Num(
                        Math.multiplyExact(
                            a.value(), b.value()
                        )
                    );
                } catch (ArithmeticException overflow) {
                    return new Expr.Mul(left, right);
                }
            }
            return new Expr.Mul(left, right);
        }

        public Expr negate(Expr inner) {
            if (inner instanceof Expr.Num n) {
                try {
                    return new Expr.Num(
                        Math.negateExact(n.value())
                    );
                } catch (ArithmeticException overflow) {
                    return new Expr.Neg(inner);
                }
            }
            return new Expr.Neg(inner);
        }
    };

    return foldExpr(expr, rewrite);
}
~~~

Test:

~~~java
Expr before = new Expr.Add(
    new Expr.Mul(
        new Expr.Num(1),
        new Expr.Var("x")
    ),
    new Expr.Num(0)
);

Expr after = simplify(before);

System.out.println(render(before)); // ((1 * x) + 0)
System.out.println(render(after));  // x

System.out.println(evaluate(before, Map.of("x", 7L)));
System.out.println(evaluate(after, Map.of("x", 7L)));
// Both print 7.
~~~

### Why Is Fold Convenient for Rewriting?

By the time the algebra runs on a parent node, **its children are already simplified ASTs**. Thus a parent rule immediately inspects simplified child results without needing manual bottom-up passes.

`simplify` leaves `before` intact: it creates or reuses `Expr` values to return `after`. Because the AST is immutable, you can compare before and after without worrying that simplification corrupted debug data.

### Constant Folding Under Overflow

For `Add(Num(Long.MAX_VALUE), Num(1))`, the evaluator must throw `ArithmeticException`. `simplify` above **does not** collapse it into a wrapped value; when `Math.addExact` throws, it keeps the `Add` node. This preserves exact error equivalence for that case.

## 23. Mathematical Identities Do Not Always Preserve Java Behavior

In standard arithmetic:

\[
0 \times x = 0
\]

Should we rewrite `Mul(Num(0), Var("missing"))` to `Num(0)`?

**No**, if required to preserve the current evaluator's observable behavior:

~~~java
Expr problematic = new Expr.Mul(
    new Expr.Num(0),
    new Expr.Var("missing")
);

// evaluate(problematic, Map.of()) throws unknown variable.
// evaluate(new Expr.Num(0), Map.of()) returns 0.
~~~

Simplifying `0*x→0` **skips evaluating `x`**, erasing a missing-variable error. In a **strictly evaluated** language with partial operations, two expressions may not be observationally equivalent in all cases.

### Similarly: Eliminating Double Negation Can Fail on Overflow

~~~java
Expr doubleNegation = new Expr.Neg(
    new Expr.Neg(
        new Expr.Num(Long.MIN_VALUE)
    )
);
~~~

In unbounded arithmetic, `-(-x)=x`. Yet `Math.negateExact(Long.MIN_VALUE)` throws `ArithmeticException` on the inner negation, so simplifying to `Num(Long.MIN_VALUE)` turns an error into a success value.

### Avoid Arbitrary Distributivity Under Checked Arithmetic

\[
a\times(b+c) = a\times b + a\times c
\]

is an algebraic identity, yet **different groupings on `long` with `Math.*Exact`** can hit overflow at different intermediate values. One form may succeed while the other throws, even when the final mathematical value fits.

To optimize safely, define the **arithmetic model and rule preconditions**: arbitrary-precision integers, wraparound, checked overflow, floats, or rationals each yield different contracts.

**Core FP lesson:** ask not only "are two expressions algebraically equal?" but also "are these transformations **equivalent across every observable behavior** of this system?"

## 24. Folds and Laziness: Limits of Value-Based Algebras

Suppose we extend the AST with:

~~~text
IfZero(condition, whenZero, otherwise)
~~~

If the evaluator computes **both branches** before choosing:

~~~text
algebra.ifZero(
    fold(condition),
    fold(whenZero),
    fold(otherwise)
)
~~~

then the **unselected branch** can still throw an unknown-variable error. That violates conditional semantics that evaluate only the selected branch.

Better designs include:

- Using a direct recursive evaluator that picks one branch before recursing into it.
- Choosing `R = Supplier<Long>` so the algebra builds **deferred computations**, invoking only the chosen branch's supplier.
- Choosing `R = Function<Environment, Result>` to pass environments and control when branches run.
- Using a richer recursion scheme when context flows top-down, or when memoization or variable scoping is needed.

Even when `foldExpr` **walks the whole tree** building suppliers/functions for every branch, it has not yet **evaluated** those branches. That distinction underpins lazy evaluation and higher-order functions.

### Adding `Let` Requires Reasoning About Scope

`Let(name, valueExpr, bodyExpr)` evaluates `bodyExpr` in an environment extended with `name`'s value, handling shadowing properly. An `R=Long` algebra with one fixed environment cannot express **passing a modified environment down to `bodyExpr`**. An algebra returning **functions of the environment** or a context-passing evaluator fits better.

Do not cram every AST extension into an existing fold using `Object` casts. **Type names and `R`** must continue to reflect the evaluation model needed.

## 25. Complete Runnable Java 17 Program for Verification

Earlier snippets were presented incrementally and not all belong at top level. Below is a **self-contained** version you can save as `ExpressionLab.java` and compile on Java 17. It uses **one fold** to print, count nodes, measure depth, and collect variable names, while keeping the direct recursive evaluator for comparison.

~~~java
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ExpressionLab {
    private ExpressionLab() {}

    sealed interface Expr permits
        Expr.Num, Expr.Var, Expr.Add, Expr.Mul, Expr.Neg {

        record Num(long value) implements Expr {}

        record Var(String name) implements Expr {
            public Var {
                Objects.requireNonNull(name);
                if (name.isBlank()) {
                    throw new IllegalArgumentException("blank name");
                }
            }
        }

        record Add(Expr left, Expr right) implements Expr {
            public Add {
                Objects.requireNonNull(left);
                Objects.requireNonNull(right);
            }
        }

        record Mul(Expr left, Expr right) implements Expr {
            public Mul {
                Objects.requireNonNull(left);
                Objects.requireNonNull(right);
            }
        }

        record Neg(Expr inner) implements Expr {
            public Neg {
                Objects.requireNonNull(inner);
            }
        }
    }

    interface Algebra<R> {
        R literal(long value);
        R variable(String name);
        R add(R left, R right);
        R multiply(R left, R right);
        R negate(R inner);
    }

    static <R> R foldExpr(Expr expr, Algebra<R> algebra) {
        Objects.requireNonNull(expr);
        Objects.requireNonNull(algebra);

        if (expr instanceof Expr.Num n) {
            return algebra.literal(n.value());
        }
        if (expr instanceof Expr.Var v) {
            return algebra.variable(v.name());
        }
        if (expr instanceof Expr.Add a) {
            R left = foldExpr(a.left(), algebra);
            R right = foldExpr(a.right(), algebra);
            return algebra.add(left, right);
        }
        if (expr instanceof Expr.Mul m) {
            R left = foldExpr(m.left(), algebra);
            R right = foldExpr(m.right(), algebra);
            return algebra.multiply(left, right);
        }
        if (expr instanceof Expr.Neg n) {
            return algebra.negate(foldExpr(n.inner(), algebra));
        }
        throw new IllegalStateException("unknown Expr subtype");
    }

    static long evaluate(
        Expr expr,
        Map<String, Long> env
    ) {
        Objects.requireNonNull(expr);
        Objects.requireNonNull(env);

        if (expr instanceof Expr.Num n) {
            return n.value();
        }
        if (expr instanceof Expr.Var v) {
            Long value = env.get(v.name());
            if (value == null) {
                throw new IllegalArgumentException(
                    "unknown variable: " + v.name()
                );
            }
            return value;
        }
        if (expr instanceof Expr.Add a) {
            long left = evaluate(a.left(), env);
            long right = evaluate(a.right(), env);
            return Math.addExact(left, right);
        }
        if (expr instanceof Expr.Mul m) {
            long left = evaluate(m.left(), env);
            long right = evaluate(m.right(), env);
            return Math.multiplyExact(left, right);
        }
        if (expr instanceof Expr.Neg n) {
            return Math.negateExact(
                evaluate(n.inner(), env)
            );
        }
        throw new IllegalStateException("unknown Expr subtype");
    }

    static long evaluateByFold(
        Expr expr,
        Map<String, Long> env
    ) {
        Objects.requireNonNull(env);
        Algebra<Long> algebra = new Algebra<>() {
            public Long literal(long v) {
                return v;
            }
            public Long variable(String name) {
                Long found = env.get(name);
                if (found == null) {
                    throw new IllegalArgumentException(
                        "unknown variable: " + name
                    );
                }
                return found;
            }
            public Long add(Long a, Long b) {
                return Math.addExact(a, b);
            }
            public Long multiply(Long a, Long b) {
                return Math.multiplyExact(a, b);
            }
            public Long negate(Long value) {
                return Math.negateExact(value);
            }
        };
        return foldExpr(expr, algebra);
    }

    static String render(Expr expr) {
        Algebra<String> algebra = new Algebra<>() {
            public String literal(long v) {
                return Long.toString(v);
            }
            public String variable(String name) {
                return name;
            }
            public String add(String a, String b) {
                return "(" + a + " + " + b + ")";
            }
            public String multiply(String a, String b) {
                return "(" + a + " * " + b + ")";
            }
            public String negate(String value) {
                return "(-" + value + ")";
            }
        };
        return foldExpr(expr, algebra);
    }

    static int countNodes(Expr expr) {
        Algebra<Integer> algebra = new Algebra<>() {
            public Integer literal(long v) {
                return 1;
            }
            public Integer variable(String name) {
                return 1;
            }
            public Integer add(Integer a, Integer b) {
                return Math.addExact(1, Math.addExact(a, b));
            }
            public Integer multiply(Integer a, Integer b) {
                return Math.addExact(1, Math.addExact(a, b));
            }
            public Integer negate(Integer value) {
                return Math.addExact(1, value);
            }
        };
        return foldExpr(expr, algebra);
    }

    static int depth(Expr expr) {
        Algebra<Integer> algebra = new Algebra<>() {
            public Integer literal(long v) {
                return 1;
            }
            public Integer variable(String name) {
                return 1;
            }
            public Integer add(Integer a, Integer b) {
                return 1 + Math.max(a, b);
            }
            public Integer multiply(Integer a, Integer b) {
                return 1 + Math.max(a, b);
            }
            public Integer negate(Integer value) {
                return 1 + value;
            }
        };
        return foldExpr(expr, algebra);
    }

    static Set<String> referencedVariables(Expr expr) {
        Algebra<Set<String>> algebra = new Algebra<>() {
            public Set<String> literal(long v) {
                return Set.of();
            }
            public Set<String> variable(String name) {
                return Set.of(name);
            }
            public Set<String> add(
                Set<String> a,
                Set<String> b
            ) {
                return union(a, b);
            }
            public Set<String> multiply(
                Set<String> a,
                Set<String> b
            ) {
                return union(a, b);
            }
            public Set<String> negate(Set<String> value) {
                return value;
            }
        };
        return foldExpr(expr, algebra);
    }

    private static Set<String> union(
        Set<String> a,
        Set<String> b
    ) {
        Set<String> merged = new HashSet<>(a);
        merged.addAll(b);
        return Set.copyOf(merged);
    }

    private static void require(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Expr sample = new Expr.Mul(
            new Expr.Add(
                new Expr.Num(2),
                new Expr.Var("x")
            ),
            new Expr.Neg(new Expr.Num(3))
        );

        Map<String, Long> env = Map.of("x", 4L);
        long direct = evaluate(sample, env);
        long folded = evaluateByFold(sample, env);
        String printed = render(sample);
        int nodes = countNodes(sample);
        int height = depth(sample);
        Set<String> variables = referencedVariables(sample);

        require(direct == -18L, "direct evaluation");
        require(folded == direct, "fold evaluation");
        require(
            printed.equals("((2 + x) * (-3))"),
            "render"
        );
        require(nodes == 6, "node count");
        require(height == 3, "depth");
        require(variables.equals(Set.of("x")), "variables");

        System.out.println("expr = " + printed);
        System.out.println("value = " + direct);
        System.out.println("nodes = " + nodes);
        System.out.println("depth = " + height);
        System.out.println(
            "vars = " + new java.util.TreeSet<>(variables)
        );
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Run in the directory containing the saved file:

~~~bash
javac --release 17 ExpressionLab.java
java ExpressionLab
~~~

Expected output:

~~~text
expr = ((2 + x) * (-3))
value = -18
nodes = 6
depth = 3
vars = [x]
ALL CHECKS PASSED
~~~

**No external libraries or preview flags required.** To include `simplify` from section 22, paste that method inside `ExpressionLab`; it uses the exact same `Expr`, `Algebra`, and `foldExpr` above.

The program uses a few `HashSet`s when merging variable names, yet mutation stays inside the function and callers receive `Set.copyOf`. All remaining calculations and AST operations leave inputs unmutated.

## 26. Running the Workshop Step by Step

If you prefer not to copy the entire program at once, work through sequentially to understand *why* each step is needed:

| Stage | What to Build | Completion Signal |
| --- | --- | --- |
| A | Define five records and construct sample tree | Builds `(2+x)*(-3)` without evaluating |
| B | Implement `evaluate` with `instanceof` | `x=4` yields `-18` |
| C | Implement `render`, preorder, and postorder | String/list matches exact order |
| D | Implement `countNodes` and `depth` | `6` and `3` |
| E | Create `Algebra<R>` and `foldExpr` | One traversal serves multiple `R`s |
| F | Write evaluator and printer from algebra | Outputs match direct recursive version |
| G | Collect variables, build function evaluator | Variable set `{"x"}`; `x=5` yields `-21` |
| H | Simplify AST without mutating original tree | `(1*x)+0` becomes `x` |
| I | Test errors, equivalence laws, stack limits | Errors/overflow never silently dropped |

Each stage has an **oracle** (expected result) to check against. Never start optimizing depth or GC before proving evaluators and algebras produce exact answers.

### Keep Inputs Fixed During Early Stages

Test in order:

~~~text
Num(7)                         → 7
Add(Num(2), Num(3))            → 5
Neg(Num(8))                    → -8
Mul(Add(Num(2),Var(x)),Neg(3)) → -18 for x=4
~~~

Once small cases pass, test deep trees, overflow, missing variables, and multi-branch trees. Isolating cases helps pinpoint bugs in newly added logic.

## 27. Debugging Recursion: Tracking the Path from Root to Error Node

An error `unknown variable: z` says which variable is missing, not **which AST branch** contains it. On large trees, include a **structured path**:

~~~text
root/mul.left/add.right/var:z
~~~

A straightforward approach passes a `path` parameter into the recursive evaluator:

~~~java
static long evaluateWithPath(
    Expr expr,
    Map<String, Long> env,
    String path
) {
    if (expr instanceof Expr.Num n) {
        return n.value();
    }
    if (expr instanceof Expr.Var v) {
        Long value = env.get(v.name());
        if (value == null) {
            throw new IllegalArgumentException(
                "unknown variable " + v.name() +
                " at " + path
            );
        }
        return value;
    }
    if (expr instanceof Expr.Add a) {
        long left = evaluateWithPath(
            a.left(), env, path + "/add.left"
        );
        long right = evaluateWithPath(
            a.right(), env, path + "/add.right"
        );
        return Math.addExact(left, right);
    }
    if (expr instanceof Expr.Mul m) {
        long left = evaluateWithPath(
            m.left(), env, path + "/mul.left"
        );
        long right = evaluateWithPath(
            m.right(), env, path + "/mul.right"
        );
        return Math.multiplyExact(left, right);
    }
    if (expr instanceof Expr.Neg n) {
        return Math.negateExact(
            evaluateWithPath(
                n.inner(), env, path + "/neg.inner"
            )
        );
    }
    throw new IllegalStateException("unknown Expr subtype");
}
~~~

With `evaluateWithPath(expression, Map.of(), "root")`, the first error identifies variable `x` at `root/mul.left/add.right`.

This snippet focuses on **missing variables**; paths are not yet attached to `ArithmeticException` on overflow. For full tracing, design an `EvaluationError` holding `path`, error kind, and safe debug info. Avoid logging raw user expressions or sensitive data without redaction policies.

### Why Avoid `System.out.println` Inside Every Node?

Printing to console inside a fold alters cost, interleaves output across threads, and pollutes tests. **Returning a trace as data** or **throwing an exception with a path** is cleaner. When logging is genuinely required as a side effect, place it at the boundary with an appropriate correlation ID.

## 28. Call Stack Limits: Deep Trees Differ from Large Trees

`foldExpr` uses **Java recursive calls**. Each descent into a tree level pushes an active frame onto the call stack. On very deep trees, the JVM can throw `StackOverflowError` even on a structurally valid AST.

Distinguish:

- **Wide, balanced trees:** many nodes, short longest path.
- **Skewed trees:** many operations chained along one branch, long longest path.

~~~text
Balanced:              Skewed:
       Add                Add
      /   \              /
    Add   Add          Add
   / \     / \         /
 ... ... ... ...      Add
                       /
                     ...
~~~

Given `n` nodes:

- Recursion visits **each node once**, so core traversal time is typically `O(n)`.
- Concurrent stack frames scale with **height h**: `O(h)`.
- Balanced trees have `h = O(log n)`.
- Skewed trees can have `h = O(n)`, easily overflowing the call stack.

### Do Not Rely on Recursive `depth` to Prevent Stack Overflow

If a tree is already too deep, calling `depth(expression)` can throw `StackOverflowError` before returning the depth. When ASTs arrive from untrusted input, enforce size/depth limits in the parser or use an **iterative traversal with an explicit stack**.

Constructing tens of thousands of nested nodes to trigger a stack overflow on a shared service machine is unnecessary: stack limits depend on JVM thread stack size and runtime flags, not a single universal threshold.

## 29. Counting Nodes with an Explicit Stack

To avoid relying on Java's call stack, use `Deque<Expr>`:

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;

static int countNodesIteratively(Expr root) {
    Objects.requireNonNull(root, "root");

    Deque<Expr> pending = new ArrayDeque<>();
    pending.push(root);
    int count = 0;

    while (!pending.isEmpty()) {
        Expr current = pending.pop();
        count = Math.addExact(count, 1);

        if (current instanceof Expr.Add a) {
            pending.push(a.right());
            pending.push(a.left());
        } else if (current instanceof Expr.Mul m) {
            pending.push(m.right());
            pending.push(m.left());
        } else if (current instanceof Expr.Neg n) {
            pending.push(n.inner());
        }
    }

    return count;
}
~~~

~~~java
System.out.println(countNodesIteratively(expression)); // 6
~~~

We push **right child before left child** because a stack is LIFO and we want the left child popped first. `Num` and `Var` have no children so nothing is pushed.

### This Is a Stack, Not a Queue

`push`/`pop` on `ArrayDeque` gives **depth-first** traversal. Using `addLast`/`removeFirst` while enqueueing children gives **breadth-first** traversal. Pick the data structure based on **required traversal order**, not merely as a recursion replacement.

### Does It Eliminate Extra Memory?

No. It moves state storage from the **call stack** to the **`ArrayDeque` on the heap**. In the worst case, an explicit stack still uses `O(n)` memory, yet is far easier to cap, bound by depth, or abort cleanly at the application level. A general iterative postorder fold needs extra state tracking **expanded nodes and child results**, not just a stack of pending nodes like preorder counting.

## 30. Trees and DAGs: Counting Occurrences vs. Distinct Objects

Because records are immutable, you can **share the same child object** across multiple places in an expression:

~~~java
Expr shared = new Expr.Add(
    new Expr.Num(1),
    new Expr.Var("x")
);

Expr repeated = new Expr.Mul(shared, shared);
~~~

The object reference graph now forms a **Directed Acyclic Graph (DAG)** with `shared` referenced twice. Semantically, it represents:

\[
(1+x)\times(1+x)
\]

Both `countNodes(repeated)` and `countNodesIteratively(repeated)` return `7`, counting **expanded tree occurrences**:

~~~text
Mul                    = 1 occurrence
Add used twice         = 2 occurrences
Num(1) used twice      = 2 occurrences
Var(x) used twice      = 2 occurrences
Total                  = 7
~~~

In memory, there are only **4 distinct AST objects by identity**: `Mul`, `Add`, `Num`, `Var`. These are two different questions:

- **Expanded node count:** how many occurrences exist in the unfolded tree? → `7`.
- **Distinct object count:** how many unique objects exist in memory? → `4`.

To count by identity, use an identity-based set rather than a normal `HashSet<Expr>`, which compares **record value equality** instead of **object identity**.

### Memoization Is Not Always Safe

For pure expressions and a stable environment, you can memoize results of a shared subtree. Yet if an evaluator reads random/clock or the environment mutates, caching returns stale values. With scoped bindings like `Let`, the exact same node can also be evaluated under **different environments**; cache keys must include scope context or avoid caching.

**Optimizations must preserve semantics, not merely reduce call counts.**

## 31. Complexity: A Shared Traversal Does Not Make Every Algebra Fast

Let:

- `n` = number of node occurrences the traversal processes.
- `h` = height/depth measured in nodes on the longest path.

| Task | Traversal Passes | Extra Costs to Watch |
| --- | --- | --- |
| `Long` evaluation | One bottom-up pass | Typically `O(n)` time, `O(h)` call stack |
| Node count | One pass | `O(n)`, `O(h)` stack |
| Depth measurement | One pass | `O(n)`, `O(h)` stack |
| String rendering via `+` | One nominal pass | String copying can exceed `O(n)` on skewed trees |
| Variable union via `Set.copyOf` | One nominal pass | Copying child sets can exceed linear cost |
| Simplifying to new AST | One pass | `O(n)` local steps here; allocations depend on node count |
| Iterative traversal with `Deque` | One pass | `O(n)` time, heap memory for pending nodes |

Key reminder: **"fold visits each node once" does not mean combining at each node is `O(1)`.**

### String Rendering Example

Each `algebra.add(left,right)` concatenates two child strings. Since Java `String` is immutable, creating new strings copies characters. On a heavily skewed tree, characters can be re-copied across many ancestor levels, pushing total string-copying cost toward `O(n^2)`.

When rendering huge ASTs, consider allocating a **single `StringBuilder`** for the render pass and appending in order, or using a `Doc` pretty-printing structure; that is an implementation optimization that leaves the immutable AST model untouched.

### Interpret Performance Limits Accurately

For a business-rule AST of a few dozen nodes, prioritize **testability and correctness**. Introduce memoization, explicit stacks, or specialized accumulator algebras only when **AST scale and measurements** genuinely demand them.

## 32. Baseline Test Table Before Extending the Grammar

| AST | Environment | Expected Result |
| --- | --- | --- |
| `Num(7)` | Empty | `7` |
| `Var("x")` | `x = -4` | `-4` |
| `Add(Num(2),Num(3))` | Empty | `5` |
| `Mul(Num(6),Num(7))` | Empty | `42` |
| `Neg(Num(8))` | Empty | `-8` |
| `Mul(Add(2,x),Neg(3))` | `x = 4` | `-18` |
| `Var("missing")` | Empty | `IllegalArgumentException` |
| `Add(Num(Long.MAX_VALUE),Num(1))` | Empty | `ArithmeticException` |
| `Neg(Num(Long.MIN_VALUE))` | Empty | `ArithmeticException` |
| `Add(Num(0),Var("x"))` | `x = 5` | `5`; still `5` after simplify |
| `Mul(Num(0),Var("missing"))` | Empty | Still fails missing variable; must not rewrite to `Num(0)` |

These are **test oracles**: expected outputs derived from the contract, not copied from the `evaluate` implementation under test.

### Plain Java Assertions Without JUnit

~~~java
Expr e = new Expr.Add(
    new Expr.Num(2),
    new Expr.Num(3)
);

if (evaluate(e, Map.of()) != 5L) {
    throw new AssertionError("2 + 3 must be 5");
}

boolean overflowDetected = false;

try {
    evaluate(
        new Expr.Add(
            new Expr.Num(Long.MAX_VALUE),
            new Expr.Num(1)
        ),
        Map.of()
    );
} catch (ArithmeticException expected) {
    overflowDetected = true;
}

if (!overflowDetected) {
    throw new AssertionError(
        "overflow must be reported"
    );
}
~~~

Place these statements inside a method like `main` or a test case. With JUnit 5, use `assertEquals` and `assertThrows`; external libraries are not required to grasp the testing principles.

## 33. Checking Relationships Between Interpretations

For any AST and environment where evaluation succeeds, we expect:

\[
evaluate(e,env)
=
evaluateByFold(e,env)
\]

When applying safe simplification rules:

\[
evaluate(e,env)
=
evaluate(simplify(e),env)
\]

These laws carry **preconditions** regarding errors and overflow. When expressions can fail, verify **matching success/failure status and error kind**, not just matching values on success.

### Testing Multiple Environments Against the Same AST

~~~java
Expr sample = new Expr.Mul(
    new Expr.Add(
        new Expr.Num(2),
        new Expr.Var("x")
    ),
    new Expr.Neg(new Expr.Num(3))
);

for (long x : new long[]{-10, 0, 4, 5, 100}) {
    Map<String, Long> env = Map.of("x", x);

    long recursive = evaluate(sample, env);
    long folded = evaluateByFold(sample, env);

    if (recursive != folded) {
        throw new AssertionError(
            "evaluator mismatch at x=" + x
        );
    }
}
~~~

This compares two traversal implementations against each other, yet must be paired with **concrete expected values** (like `x=4 → -18`) in case both share a formula bug. With large random integers, overflow can occur, so property-based suites must **explicitly specify error cases** rather than swallowing arbitrary exceptions.

### Checking Structural Equality of the Original Tree

~~~java
Expr original = new Expr.Add(
    new Expr.Mul(
        new Expr.Num(1),
        new Expr.Var("x")
    ),
    new Expr.Num(0)
);

Expr snapshot = original;
Expr simplified = simplify(original);

if (!original.equals(snapshot)) {
    throw new AssertionError("original tree changed");
}

if (!simplified.equals(new Expr.Var("x"))) {
    throw new AssertionError("rewrite failed");
}
~~~

With immutable records, `snapshot = original` keeps the same reference; checking `original.equals(snapshot)` is a **very weak illustrative check** (nearly tautological on the same object), not general proof for mutable structures. To catch real mutation bugs on mutable trees, construct an **independent expected value/representation before transformation** and compare afterward. In our `Expr` record model, having no setters and no mutable fields provides a much stronger foundation for immutability.

## 34. Tiered Hands-On Exercises

Write code using **Java 17 without preview features**, based on section 4's `Expr` AST and section 16's `foldExpr`. For each exercise, provide **data types, methods, value tests, and error tests** where applicable. Never rely solely on your own implementation's output as the expected oracle.

### Exercise 1 — Draw and Construct an AST

Expression:

\[
(5+x)\times(2+(-y))
\]

Tasks:

1. Draw the tree with `Mul`, two `Add`s, `Neg`, `Num`, and `Var`.
2. Construct it using Java records.
3. Predict `render`, node count, and depth before running.
4. Evaluate with `x=3`, `y=1`.

**Self-check:** value is `8`; node count is `8`; depth is `4` under the leaf-depth-`1` convention.

### Exercise 2 — Recursion and Pattern Matching

Rewrite `evaluate` from scratch using only the five-constructor grammar. Use Java 17's `if (expr instanceof Expr.Add add)`. Write a dedicated test for each constructor, and test that the left child evaluates before the right child when both can throw.

### Exercise 3 — Unbound Variable Error

Build `Add(Var("x"), Var("y"))` with an environment containing only `x=3`. Specify the error message and verify the evaluator does not default `y` to `0`. Create a `Result` variant or sealed error type so callers distinguish `UnknownVariable` from `Overflow`.

### Exercise 4 — Rendering and Parentheses

Given:

~~~text
Mul(Add(Num(1), Num(2)), Num(3))
~~~

Implement `render` returning `"((1 + 2) * 3)"`. Explain why `"1 + 2 * 3"` would be parsed differently; then add operator-precedence rules to omit redundant parentheses **while preserving exact meaning**.

### Exercise 5 — Preorder and Postorder

Write both traversal functions returning `List<String>` per sections 11–12 without static accumulators. Write tests checking exact label order on `(2+x)*(-3)`. Explain why arithmetic evaluation naturally needs child values before the parent node.

### Exercise 6 — Inorder with Unary Operators

Define inorder rules emitting minus **before** the subtree for `Neg`, and left–operator–right for `Add`/`Mul`. Write a function returning a token list (not a plain string) illustrating why inorder traversal differs from properly parenthesized rendering.

### Exercise 7 — Node Count and Depth

Write `countNodes` and `depth` directly using recursion. Build at least three trees: a single leaf, nested `Neg`s, and a balanced add/mul tree. Test consistently under the leaf-depth-`1` convention without mixing **edge count** and **node count**.

### Exercise 8 — Build Your Own Algebra

Declare `interface Algebra<R>` with five methods and implement `foldExpr` using `instanceof`. Demonstrate with one `R=String` example and one `R=Integer` example that **traversal logic stays unchanged across goals**.

### Exercise 9 — Evaluation Fold and Correctness

Write an `R=Long` algebra using `Math.addExact`/`multiplyExact`/`negateExact`. Verify `evaluateByFold(e,env) == evaluate(e,env)` on valid trees and matching error types on overflow cases.

### Exercise 10 — Collecting Variable Names

Write an `R=Set<String>` algebra. For:

~~~text
Add(Var("x"), Mul(Var("x"), Var("y")))
~~~

expect set `{"x","y"}` with size `2`, not `3`. Explain why the Set result has no ordering guarantee and analyze the cost of copying sets at every node.

### Exercise 11 — Fold Returning a Function

Build `Algebra<Function<Map<String,Long>,Long>>` like `buildEvaluator`. Invoke **the same evaluator** with `x=4` and `x=5` and compare against direct recursion. Explain why the returned function is a first-class value, yet not compiled bytecode.

### Exercise 12 — Safe Simplification

Write `simplify` with rules:

~~~text
0 + e → e
e + 0 → e
1 * e → e
e * 1 → e
Num(a) + Num(b) → Num(addExact(a,b))  if no overflow
Num(a) * Num(b) → Num(multiplyExact(a,b)) if no overflow
Neg(Num(a)) → Num(negateExact(a)) if no overflow
~~~

For `Add(Mul(Num(1),Var("x")),Num(0))`, expect `Var("x")`. Verify the original tree keeps its original value and structure.

### Exercise 13 — Counterexample for `0*x=0`

Build `Mul(Num(0),Var("missing"))`, evaluate under an empty environment, and explain why rewriting to `Num(0)` **violates the evaluator's error contract**. Propose an extra condition making the rule safe (e.g., proving the other branch evaluates without error in all relevant environments).

### Exercise 14 — Double Negation and Overflow

Test:

~~~text
Neg(Neg(Num(Long.MIN_VALUE)))
~~~

Compare evaluator behavior against rewriting to `Num(Long.MIN_VALUE)`. Why cannot `-(-x)=x` be applied unconditionally under `Math.negateExact`?

### Exercise 15 — Adding Subtraction

Extend the AST with `Sub(Expr left,Expr right)`:

1. Update `permits` and add the record.
2. Add `subtract(R left,R right)` to `Algebra<R>`.
3. Update `foldExpr`.
4. Update evaluator with `Math.subtractExact`, renderer, counter, depth, variable collector, and simplifier.
5. Test **non-commutativity**: `Sub(Num(7),Num(2))=5`, whereas swapping yields `-5`.

Forgetting to update an existing algebra causes a compile error for the missing abstract method—useful compiler assistance when extending ADT variants.

### Exercise 16 — Adding Safe Division

Add `Div(left,right)`, specify **integer division rounding toward zero**, reject division by `0`, and explicitly handle `Long.MIN_VALUE / -1` (where standard Java integer division overflows mathematically). Never assume Java `a / b` throws on every overflow.

Write tests for:

~~~text
Div(Num(7),Num(2))               → 3
Div(Num(-7),Num(2))              → -3
Div(Num(7),Num(0))               → error
Div(Num(Long.MIN_VALUE),Num(-1)) → error per policy
~~~

Examine why algebraic laws for division require divisibility, domain, and error preconditions.

### Exercise 17 — Lazy Conditional Branching

Add `IfZero(condition,whenZero,otherwise)`. Construct:

~~~text
IfZero(Num(0), Num(42), Var("missing"))
~~~

Expected output is `42`, not a missing-variable error. Build a recursive evaluator that evaluates only the chosen branch; then try an algebra returning `Supplier<Long>` or `Function<Environment,Long>` to defer branch evaluation. Explain why an eager `R=Long` algebra fails the semantics.

### Exercise 18 — Bindings and Free Variables

Extend with `Let("x",Num(2),Add(Var("x"),Var("y")))`. Distinguish:

- **Variable names appearing:** `x` and `y`.
- **Free variables of the whole expression:** `y` only.

Write an evaluator supporting shadowing (without mutating the caller's map) and explain why section 20's simple set union mishandles bindings.

### Exercise 19 — Iterative Traversal and Deep Trees

Implement `countNodesIteratively` using `ArrayDeque`. Compare against `countNodesWithFold` on small and medium trees. Construct a skewed tree with depth **bounded in a test environment** and examine why an explicit stack helps. Never intentionally trigger `StackOverflowError` on shared production hosts.

### Exercise 20 — Trees vs. DAGs

Build `shared = Add(Num(1),Var("x"))` and `Mul(shared,shared)`. Explain why expanded node count is `7` while distinct object count is `4`. Propose an identity-based algorithm to count unique objects, and discuss when memoization is safe if the same subtree runs under varying environments.

### Exercise 21 — Property-Based Law Checks with Generated Trees

Randomly generate small ASTs up to depth `4` with literals in `-5..5` and a fixed environment. For every tree that evaluates successfully:

~~~text
evaluate(e, env) == evaluateByFold(e, env)
evaluate(e, env) == evaluate(simplify(e), env)
~~~

Save the seed for reproducibility; if an expression fails, assert matching error types or exclude under an **explicitly stated precondition** rather than silently ignoring errors.

### Exercise 22 — Design Report

Compare three approaches:

1. Writing a separate recursive function per goal.
2. Using one `foldExpr` with multiple `Algebra<R>` implementations.
3. Using the object-oriented Visitor pattern.

Evaluate **where code changes when adding a new node type**, adding a new interpretation, type safety, debuggability, and recursion limits. Do not choose solely by shortest line count.

## 35. Self-Assessment Criteria

Grade your work against observable criteria:

| Criterion | Required Evidence |
| --- | --- |
| Typed AST | Sealed hierarchy permitting only the five defined nodes; constructors reject null children |
| Java 17 syntax | No preview pattern-switch; compiles cleanly on standard Java 17 |
| Sound recursion | Every node kind handled; clear base cases |
| Numeric result | Sample tree with `x=4` evaluates to `-18` |
| Render | Outputs `"((2 + x) * (-3))"` |
| Traversals | Preorder/postorder labels match exact order |
| Count and depth | `6` nodes, depth `3` |
| Generic algebra | `foldExpr` is agnostic to concrete result type |
| Multiple interpreters | Evaluation, string rendering, count, depth, and variable collection share the fold |
| Explicit errors | Missing variables and overflow never turn into `0` |
| Semantics-preserving simplification | Value and error tests pass; dangerous identities avoided |
| Immutability | Evaluation/rewriting leaves input AST unchanged |
| Resource awareness | Recognizes stack overflow and String/Set copying costs |
| Independent tests | Expected results come from the contract, not just comparing two potentially wrong implementations |

### Bugs Commonly Caught by Boundary Tests

- Forgetting the `Neg` branch in `foldExpr`.
- Computing `Mul` as addition or swapping arguments in a newly added subtraction node.
- Using unchecked `+` or `*` when exact arithmetic is required.
- Returning null for a missing variable and hitting an accidental `NullPointerException` on unboxing.
- Using `Set<String>` yet expecting occurrence count instead of distinct variable count.
- Confusing edge-count depth with node-count depth.
- Using `HashSet<Expr>` to count objects by identity rather than value.
- Simplifying `0 * unknownVar` and hiding errors.
- Eliminating two consecutive `Neg`s while forgetting `Long.MIN_VALUE`.
- Assuming an eager fold automatically handles lazy conditional branches.

**Strong work explains why each transformation is sound, not just printing the right answer for one sample.**

## 36. Common Misconceptions When Learning Tree Folds

| Misconception | Correction |
| --- | --- |
| "Fold is only for lists." | Fold applies to many recursive data types, including ASTs |
| "Fold is just a hidden loop." | Fold follows tree structure and algebras handle constructors; not simply linear iteration |
| "Pattern matching generates the algorithm." | Pattern matching only discriminates variants; **you still write the recursion and formulas** |
| "Sealed interfaces make `if` chains exhaustive automatically." | `if` chains still need all variants handled; Java does not check `if` exhaustiveness like finalized pattern switch |
| "Records make every object deeply immutable." | Records lock reference fields, not mutable collections inside |
| "Fold is always `O(n)` for every task." | Algebras merging Strings or Sets can cost more per node |
| "Every algebraic law holds for `long`." | Checked overflow and missing-variable errors change observational equivalence |
| "`0*x` can always rewrite to `0`." | Eager evaluators still evaluate `x`, which may fail |
| "Double negation always cancels." | `Long.MIN_VALUE` overflows under `negateExact` |
| "Pure functions never throw exceptions." | Pure functions can have deterministic error contracts |
| "Mutation is forbidden everywhere." | Isolated local mutation can be a valid implementation detail |
| "Environment is just a global map." | Explicit environments clarify testing, scoping, and concurrency |
| "Fold is mandatory for every AST." | Direct recursion can be clearer for single-purpose passes or top-down context passing |
| "Every branch in a fold is lazy." | `R=Long` here is eager; thunks/functions are needed to defer evaluation |
| "Many nodes always overflow the stack." | Tree depth, not node count alone, drives call stack usage |
| "A shared node is evaluated only once." | Standard fold visits each occurrence; memoization requires explicit design |
| "JDK 17 has standard pattern switch." | Pattern matching for `instanceof` is standard; pattern switch in Java 17 is preview |
| "Testing `x=4` is enough for the evaluator." | Must also test leaves, errors, overflow, boundaries, and equivalence laws |

## 37. Completion Checklist

1. Does the AST grammar specify all variants and child counts accurately?
2. Do records guard against blank variable names, null children, and stated invariants?
3. Does the code compile on Java 17 without preview flags?
4. Do recursive functions have explicit leaf base cases to terminate?
5. Does `evaluate` take `environment` explicitly without mutating it?
6. Do missing variables raise clear errors instead of defaulting to `0`?
7. Is `long` overflow handled under a consistent policy?
8. Does `render` protect operator precedence with parentheses?
9. Are preorder/postorder sequences ordered accurately and tested independently?
10. Is depth defined consistently by nodes or edges across code and tests?
11. Does `foldExpr` handle all five variants and recurse on children before calling the algebra?
12. Does each `Algebra<R>` have a clear goal and return type?
13. Do the direct recursive evaluator and fold evaluator agree on valid trees?
14. Are error behaviors consistent across both evaluators per contract?
15. Does variable collection preserve distinct names without relying on Set iteration order?
16. Does `simplify` leave input unchanged and preserve observable errors?
17. Are unsafe `0*x` and double-negation rules avoided under checked arithmetic?
18. If adding `IfZero`, are unselected branches evaluated lazily?
19. If adding `Let`, are scoping and free variables modeled accurately?
20. Is there a depth limit or iterative traversal plan for very deep ASTs?
21. When subtrees are shared, are expanded occurrences distinguished from unique identities?
22. Are String concatenation and Set copying costs recognized?
23. Are tests built from hand-crafted trees and independent expected values, not just comparing two potentially buggy functions?
24. Are Java version, run commands, sample output, and error reporting documented?
25. Are I/O and debug logging kept outside the AST processing core wherever possible?

## 38. Key Takeaways

**An expression tree is a recursive data type.** Java 17 `sealed interface` and `record` model `Num`, `Var`, `Add`, `Mul`, and `Neg` cleanly with type safety and without mutating state. **Pattern matching for `instanceof`** dispatches on each node kind; **structural recursion** combines subtree results to evaluate, format, and measure tree shape.

**Folding (`foldExpr`) abstracts traversal, while `Algebra<R>` expresses each constructor's semantics.** Pick `R=Long` to evaluate, `R=String` to render, `R=Integer` to count or measure depth, `R=Set<String>` to collect variables, `R=Expr` to simplify, or `R=Function<Environment,Long>` to build a deferred evaluator. This is a concrete application of higher-order functions, algebraic data types, and functional thinking.

**Correctness is more than mathematical equality.** With checked `long` overflow, unbound variables, and strict evaluation, identities like `0*x→0` or `-(-x)→x` can alter observable errors. Always verify **values, errors, evaluation order, and effect boundaries** when transforming trees, while keeping recursion depth, shared subtrees, and algebra costs in mind on large ASTs.

From this exercise, what matters most is not memorizing the term *catamorphism*, but knowing how to **turn recursive structures into typed, testable, reusable transformations that stay clear enough to extend without breaking invariants**. That foundation carries directly into parsers, compilers, rule engines, query expressions, and recursive domain models in real software.
