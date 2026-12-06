# Unary, multivariable, and structured-output functions

A function is a way to describe a rule that assigns to each valid input exactly one output. In mathematics and computer science, an input can be a single value, a tuple consisting of multiple components, or a complex object; an output can also be a number, a vector, a record, a matrix, or a data structure.

Distinguishing unary functions, multivariable functions, and structured-output functions helps us model data accurately, read function types, and clearly identify the result an algorithm promises to return. This lesson builds the concepts from domain and codomain, then extends to Cartesian products, multivariable functions, and structured output types.

## 1. Functions and notation

Given two sets \(A\) and \(B\), a **function** from \(A\) to \(B\), denoted:

\[
f:A\to B
\]

is a rule that assigns to each element \(a\in A\) exactly one element \(b\in B\). We write \(f(a)=b\).

Three components must be distinguished:

- **Domain** \(A\): the set of all inputs that the function accepts.
- **Codomain** \(B\): the set to which the outputs are specified to belong.
- **Image/range** \(f(A)\): the set of outputs that actually occur as the input ranges over \(A\).

By definition:

\[
f(A)=\{f(a)\mid a\in A\}\subseteq B
\]

For example, consider:

\[
f:\mathbb{R}\to\mathbb{R},\qquad f(x)=x^2
\]

Both the domain and codomain are \(\mathbb{R}\), but the image/range is:

\[
f(\mathbb{R})=[0,+\infty)
\]

Because the square of a real number is non-negative, the function does not produce negative numbers. The codomain does not necessarily equal the image/range.

### Conditions for a rule to be a function

A rule from \(A\) to \(B\) must satisfy two requirements:

1. Each input in \(A\) has an output.
2. Each input in \(A\) has only one output.

If an input has two different outputs, that rule is not a function. If there is an input in \(A\) not assigned an output, that rule is not a total function on \(A\).

For example, the relation:

\[
R=\{(1,a),(1,b),(2,a)\}
\]

is not the graph of a function from \(\{1,2\}\) to \(\{a,b\}\), because input 1 is related to both \(a\) and \(b\).

## 2. Unary functions

A **unary function** takes one input, usually denoted:

\[
f:A\to B,\qquad y=f(x)
\]

Where \(x\) is the input variable and \(y\) is the corresponding output.

Examples:

- \(f:\mathbb{R}\to\mathbb{R}\), \(f(x)=2x+3\).
- \(g:\mathbb{N}\to\mathbb{N}\), \(g(n)=n^2\).
- \(h:\mathbb{R}\setminus\{0\}\to\mathbb{R}\), \(h(x)=1/x\).

Function \(h\) has a domain excluding 0 because division by 0 is undefined in the real numbers.

### One expression can have multiple domains

Consider the expression \(p(x)=\sqrt{x-2}\). When working over real numbers, the natural domain is:

\[
A=[2,+\infty)
\]

We can view \(p\) as the function:

\[
p:[2,+\infty)\to\mathbb{R},\qquad p(x)=\sqrt{x-2}
\]

The image/range of the function is \([0,+\infty)\). If we change the domain or codomain, we are describing a function with a different specification, even though the formula may look the same.

### Injective, surjective, and bijective functions

These properties describe how a function links the domain with the codomain:

- **Injective:** if \(f(a_1)=f(a_2)\) then \(a_1=a_2\). Two different inputs cannot have the same output.
- **Surjective:** for every \(b\in B\), there exists \(a\in A\) such that \(f(a)=b\). Every element of the codomain is reached.
- **Bijective:** both injective and surjective. Each element of \(B\) corresponds to exactly one element of \(A\).

For example, \(f:\mathbb{R}\to\mathbb{R}\), \(f(x)=x^2\) is not injective because \(f(1)=f(-1)\), and not surjective because no real number is mapped to a negative number. However, the function \(g:\mathbb{R}\to[0,+\infty)\), \(g(x)=x^2\) is still not injective, even though it is surjective onto the chosen codomain.

Injectivity and surjectivity depend on both the formula and the domain and codomain.

## 3. Multivariable functions

A **multivariable function** takes multiple inputs simultaneously. If the variables belong respectively to \(A_1,A_2,\ldots,A_n\), the natural input domain is represented by the Cartesian product:

\[
A_1\times A_2\times\cdots\times A_n
\]

An \(n\)-variable function has the form:

\[
f:A_1\times A_2\times\cdots\times A_n\to B
\]

and is written:

\[
f(x_1,x_2,\ldots,x_n)
\]

Each valid input tuple \((x_1,\ldots,x_n)\) must be assigned exactly one output in \(B\).

### Example: distance in the plane

The function computing the squared distance from point \((x,y)\) to the origin:

\[
d^2:\mathbb{R}\times\mathbb{R}\to\mathbb{R}
\]

\[
d^2(x,y)=x^2+y^2
\]

Here the input is a pair of real numbers. For \((3,4)\), we have \(d^2(3,4)=9+16=25\), so the distance is \(5\).

If we want to return the distance instead of the squared distance, we define:

\[
d(x,y)=\sqrt{x^2+y^2}
\]

The two functions have the same inputs but represent two different quantities.

### Example: value depending on multiple quantities

Suppose delivery cost depends on distance \(d\), weight \(w\), and service type \(s\). It can be modeled as:

\[
Cost:D\times W\times S\to\mathbb{R}_{\ge0}
\]

\[
Cost(d,w,s)=Base(s)+Rate(s)\cdot d+WeightFee(w,s)
\]

The input domain is the product of three sets: valid distances, valid weights, and service types. Stating the domain clearly helps avoid meaningless inputs such as negative weights or nonexistent service types.

### Multiple variables as a single tuple input

In terms of sets, a multivariable function can be viewed as a function taking a tuple:

\[
f:A\times B\to C
\]

Each input is a pair \((a,b)\). Writing \(f(a,b)\) is simply convenient notation to emphasize the two components of the tuple.

For instance, \(f(x,y)=x+y\) can be viewed as a function on pairs of real numbers:

\[
f:\mathbb{R}^2\to\mathbb{R}
\]

This is useful in programming: a function taking two parameters can be modeled as a function taking a single tuple-typed value containing two components.

## 4. Domain of a multivariable function

The domain of a multivariable function is often a subset of a Cartesian product, constrained by conditions on individual variables or joint conditions across multiple variables.

Example:

\[
f(x,y)=\frac{1}{x-y}
\]

When considered over real numbers, the denominator must be nonzero. The domain is:

\[
D_f=\{(x,y)\in\mathbb{R}^2\mid x\ne y\}
\]

Another example:

\[
g(x,y)=\sqrt{9-x^2-y^2}
\]

For the square root to be meaningful in the real numbers, we need:

\[
x^2+y^2\le9
\]

Therefore the domain is the closed disk of radius 3, including its boundary.

One should not assume by default that the domain is the entire Cartesian product. One must consider the operations in the formula and the business constraints of the problem.

## 5. Structured-output functions

The codomain of a function does not have to be a set of numbers. It can be a set of objects having multiple components. Such a function still assigns exactly one value to each input, but that value is a structure.

### Functions returning a tuple

Consider the function:

\[
F:\mathbb{R}\to\mathbb{R}\times\mathbb{R},\qquad
F(t)=(t,t^2)
\]

Each input \(t\) yields a pair consisting of two components: \(t\) and \(t^2\). For example:

\[
F(3)=(3,9)
\]

The output is a single value belonging to \(\mathbb{R}\times\mathbb{R}\), even though that value contains two components.

### Vector-valued functions

A function can return an \(m\)-dimensional vector:

\[
F:\mathbb{R}^n\to\mathbb{R}^m
\]

For example, a linear transformation in the plane:

\[
T(x,y)=(2x-y,\ x+3y)
\]

The function takes a two-dimensional vector and returns another two-dimensional vector. We can write:

\[
T:\mathbb{R}^2\to\mathbb{R}^2
\]

and describe it with a matrix:

\[
T(\mathbf{x})=
\begin{bmatrix}
2&-1\\
1&3
\end{bmatrix}
\mathbf{x}
\]

With \(\mathbf{x}=(x,y)^T\), the result is a vector with two coordinates.

### Functions returning a record

In software, the output is often a record with named fields. For example, a function computing order information can return:

\[
Summary:\ Order\to
String\times\mathbb{N}\times\mathbb{R}_{\ge0}
\]

The returned value may contain the order code, item count, and total amount. In source code, this structure is often represented by a record or object:

~~~text
OrderSummary {
    orderCode: String
    itemCount: Integer
    total: Decimal
}
~~~

Records and tuples are both multi-component structures. Tuples usually rely on the position of components; records rely on field names, making the meaning of each component clearer.

### Functions returning a matrix or data structure

A function can take a matrix and return a transformed matrix:

\[
Transpose:\mathbb{R}^{m\times n}\to\mathbb{R}^{n\times m}
\]

Or a classification function can return a set of labels:

\[
Labels:Input\to\mathcal{P}(Label)
\]

Where \(\mathcal{P}(Label)\) is the power set of \(Label\), i.e., the set of all subsets of the label set. Each input is mapped to a specific set of labels.

An output that is a set is still a single value of the function. This differs from an arbitrary multi-valued relation, in which an input may be associated with multiple separate outputs without bundling them into a single structured value.

## 6. Multivariable functions vs. multi-component-output functions

These two concepts are easily confused because both have multiple values appearing in their notation, yet they describe two different sides of a mapping.

| Kind of function | Input structure | Output structure | Example |
|---|---|---|---|
| Unary, single output | One value \(x\) | One value \(y\) | \(f(x)=x^2\) |
| Multivariable, single output | Tuple \((x,y)\) | One value | \(g(x,y)=x+y\) |
| Unary, structured output | One value \(t\) | Tuple \((u,v)\) | \(F(t)=(t,t^2)\) |
| Multivariable, structured output | Tuple of multiple inputs | Tuple or record | \(H(x,y)=(x+y,xy)\) |

Example:

\[
H:\mathbb{R}^2\to\mathbb{R}^2,\qquad
H(x,y)=(x+y,xy)
\]

This function takes two numbers and returns a pair consisting of their sum and product. For \((2,5)\), the output is \((7,10)\).

The number of input variables does not determine the number of output components. A unary function can return a vector; a multivariable function can return just a single number.

## 7. Projections and separating output components

If a function returns a pair:

\[
F:A\to B\times C
\]

we can extract each component separately using projection functions:

\[
\pi_1:B\times C\to B,\qquad \pi_1(b,c)=b
\]

\[
\pi_2:B\times C\to C,\qquad \pi_2(b,c)=c
\]

From these we define:

\[
f_1=\pi_1\circ F:A\to B
\]

\[
f_2=\pi_2\circ F:A\to C
\]

and:

\[
F(a)=(f_1(a),f_2(a))
\]

Thus, a function returning a pair can be described by two component functions with the same domain.

For example, with \(F(t)=(t,t^2)\), we have:

\[
f_1(t)=t,\qquad f_2(t)=t^2
\]

The two component functions together determine the tuple output. This decomposition is useful when a result needs to be verified or processed field by field.

## 8. Representation in programming

### Functions taking multiple parameters

In many programming languages, a multivariable function is written using multiple parameters:

~~~text
function distance(x, y) {
    return sqrt(x * x + y * y);
}
~~~

Mathematically, the function has the type:

\[
distance:\mathbb{R}^2\to\mathbb{R}_{\ge0}
\]

with domain being pairs of real numbers.

### Functions returning a structure

A function can return an object containing multiple results:

~~~text
function summarizeOrder(order) {
    return {
        code: order.code,
        itemCount: order.items.length,
        total: calculateTotal(order.items)
    };
}
~~~

This can be modeled as:

\[
summarizeOrder:Order\to
OrderCode\times\mathbb{N}\times Money
\]

This type contract states that each valid order produces a summary having all three components. One must clearly define the total calculation rule and the valid domain of values for each field.

### Functions that can fail

A total mathematical function must return a value for every input in its domain. In a program, string parsing or lookup can fail. Instead of ignoring this case, we can expand the codomain to represent possible outcomes:

\[
parseInt:String\to Option(\mathbb{Z})
\]

Where Option can be Some(n) if parsing succeeds or None if invalid. The function still returns exactly one value of type Option for each input string.

Another way to model this is:

\[
lookup:Key\to Result(Value,Error)
\]

The result is a structured value representing success or error. This differs from saying the function has no output; we have brought the failure state into the codomain of the function.

### Partial functions and total functions

In mathematics, a rule defined only on part of an input set can be modeled as a function from a subdomain:

\[
f:A'\to B,\qquad A'\subseteq A
\]

If we want to use all of \(A\) as the input domain, we must clearly specify the behavior for the remaining cases, such as returning Option, Result, or a meaningful default value. One should not silently treat an undefined computation as a valid output.

## 9. Operations and properties of functions

### Function composition

Let \(f:A\to B\) and \(g:B\to C\). The composite function:

\[
g\circ f:A\to C
\]

is defined by:

\[
(g\circ f)(a)=g(f(a))
\]

We perform \(f\) first and then feed the result into \(g\). Composition is associative:

\[
h\circ(g\circ f)=(h\circ g)\circ f
\]

provided the domains and codomains match.

### Equality of functions

Two functions \(f:A\to B\) and \(g:A\to B\) are equal when they have the same domain, the same codomain, and:

\[
\forall x\in A,\quad f(x)=g(x)
\]

This is the principle of extensional equality. Two different implementations can represent the same function if they produce the same output for every input in the domain.

### Constant functions and identity functions

- A constant function \(c:A\to B\) always returns a single value \(b_0\in B\): \(c(a)=b_0\).
- The identity function \(id_A:A\to A\) leaves the input unchanged: \(id_A(a)=a\).

The identity function is the identity element of function composition:

\[
f\circ id_A=f,\qquad id_B\circ f=f
\]

## 10. Workflow for modeling a function

When turning a requirement into a function definition or function signature in a program, carry out the following steps:

1. **Identify the inputs:** how many components are there, what data types do they have, and what domain does each component belong to?
2. **Identify the domain:** are there conditions such as a nonzero denominator, non-negative numbers, or an identifier that must exist?
3. **Identify the output:** does the function return a single value, tuple, record, vector, matrix, set, or a result type that can carry errors?
4. **Identify the codomain:** describe the type and bounds of every valid output.
5. **Write the mapping rule:** state clearly how each input is transformed into which output.
6. **Check single-valuedness:** the same input under the same conditions must have exactly one result by the definition of a function.
7. **Check examples and boundaries:** test ordinary values, empty values, extreme values, and error cases to find gaps in the specification.

A clear function signature can be viewed as a mathematical contract: it describes what the function accepts and what kind of result the function must return.

## 11. Common misconceptions

- **Confusing codomain with image/range:** the codomain is the set of allowed outputs; the image/range consists only of outputs actually reached.
- **Not stating the domain:** the same formula can produce different functions when the input domain changes.
- **Confusing multivariable functions with multi-output functions:** multiple variables refers to the input; structured output refers to the returned value.
- **Thinking a tuple consists of multiple separate results:** a tuple is a single value having multiple components.
- **Confusing relations with functions:** a relation can assign multiple outputs to the same input or assign no output at all.
- **Ignoring component types:** a returned record must specify the type and meaning of each field.
- **Hiding out-of-domain errors:** an undefined computation must be excluded from the domain or explicitly represented via the result type.
- **Assuming an inverse function always exists:** a total inverse function requires the original function to be bijective.

## 12. Self-check

**Exercise 1.** Given \(f:\mathbb{R}\to\mathbb{R}\), \(f(x)=x^2\). What are the domain, codomain, and image/range?

The domain is \(\mathbb{R}\), the codomain is \(\mathbb{R}\), and the image/range is \([0,+\infty)\).

**Exercise 2.** How many input variables does \(g(x,y)=x+y\) have, and what is the output type if \(x,y\in\mathbb{R}\)?

The function has two input variables and one output belonging to \(\mathbb{R}\). It can be written \(g:\mathbb{R}^2\to\mathbb{R}\).

**Exercise 3.** Is \(F(t)=(t,t^2)\) a two-variable function?

No. The function takes only one variable \(t\); the output is a pair having two components. It can be written \(F:\mathbb{R}\to\mathbb{R}^2\).

**Exercise 4.** Why is \(f(x)=1/x\) not a function from all of \(\mathbb{R}\) to \(\mathbb{R}\) according to the given formula?

Because the formula is undefined at \(x=0\). One can restrict the domain to \(\mathbb{R}\setminus\{0\}\).

**Exercise 5.** Can a function returning Result<Data, Error> be viewed as a total function?

Yes, if for every input in the domain, the function always returns exactly one value of type Result<Data, Error>. Error cases are represented as a valid kind of output.

Unary functions, multivariable functions, and structured-output functions all follow the same principle: every input in the domain must be assigned exactly one output in the codomain. By clearly describing the domain, input types, and output structure, we can construct more accurate mathematical formulas, function signatures, and program contracts.
