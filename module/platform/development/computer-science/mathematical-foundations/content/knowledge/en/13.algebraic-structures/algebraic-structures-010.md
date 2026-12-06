# Product structures and combining algebraic systems

In many problems, an object has multiple components and each component obeys its own algebraic rules. For example, a program state may consist of a counter, a permission set, and a connection state; a point in space has multiple coordinates; a data record combines multiple fields. **Product structures** provide a way to combine structures into a new structure over tuples of values.

The core idea is to take the Cartesian product of the underlying sets and define operations coordinate-wise. As a result, properties such as associativity, identity elements, inverse elements, and lattice laws can be inherited from each component. This lesson presents how to construct products of algebraic structures, which properties are preserved, limitations to watch out for, and applications when combining models in computer science.

## 1. From Cartesian products to algebraic structures

Given two sets \(A\) and \(B\). Their Cartesian product is:

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}
\]

Each element of the product is an ordered pair. For multiple sets:

\[
A_1\times A_2\times\cdots\times A_n
\]

each element is a tuple \((a_1,a_2,\ldots,a_n)\), where \(a_i\in A_i\).

If each set \(A_i\) comes with operations, we can define operations on the product by applying the corresponding operation to each component. This construction is called the **direct product** of structures.

For example, on \(\mathbb{Z}\times\mathbb{Z}\), define addition:

\[
(a,b)+(c,d)=(a+c,b+d)
\]

We add the first coordinate to the first coordinate, and the second coordinate to the second coordinate. The element \((3,5)\) added to \((2,7)\) gives:

\[
(3,5)+(2,7)=(5,12)
\]

This is familiar vector addition, and also a basic example of the product of two algebraic structures.

## 2. Defining operations coordinate-wise

Suppose we have two structures of the same type with underlying sets \(A\), \(B\) and binary operations \(\star_A\), \(\star_B\), respectively. We define the operation on \(A\times B\):

\[
(a_1,b_1)\star(a_2,b_2)
=(a_1\star_A a_2,\ b_1\star_B b_2)
\]

For \(n\) structures:

\[
(a_1,\ldots,a_n)\star(b_1,\ldots,b_n)
=(a_1\star_1 b_1,\ldots,a_n\star_n b_n)
\]

An important requirement is that the operations must have compatible types: the result at coordinate \(i\) must belong to the set \(A_i\). When each operation is closed on its corresponding set, the product operation is also closed on the Cartesian product.

If the structures have identity elements \(e_i\), the identity element of the product is the tuple:

\[
e=(e_1,e_2,\ldots,e_n)
\]

If inverses exist, we take inverses coordinate-wise:

\[
(a_1,\ldots,a_n)^{-1}
=(a_1^{-1},\ldots,a_n^{-1})
\]

For unary operations or constants included in the algebraic signature, we likewise define them component-wise.

## 3. Products of semigroups and monoids

### Product of semigroups

A **semigroup** is a nonempty set together with a closed and associative binary operation:

\[
(a\star b)\star c=a\star(b\star c)
\]

If \(A\) and \(B\) are two semigroups, the product operation on \(A\times B\) is also associative. Indeed:

\[
((a,b)\star(c,d))\star(e,f)
\]

\[
=(a\star_A c,\ b\star_B d)\star(e,f)
\]

\[
=( (a\star_A c)\star_A e,\ (b\star_B d)\star_B f)
\]

Since each component operation is associative, this expression equals:

\[
(a\star_A(c\star_A e),\ b\star_B(d\star_B f))
\]

which is precisely:

\[
(a,b)\star((c,d)\star(e,f))
\]

Thus the product of two semigroups is a semigroup.

### Product of monoids

A **monoid** is a semigroup with an identity element \(e\), satisfying:

\[
e\star a=a\star e=a
\]

If \(A,B\) are two monoids with identity elements \(e_A,e_B\), then \(A\times B\) is a monoid with identity element:

\[
(e_A,e_B)
\]

For example, consider:

- \((\mathbb{N}_0,+,0)\): nonnegative natural numbers with addition and identity 0.
- \((\mathbb{N}_0,\times,1)\): nonnegative natural numbers with multiplication and identity 1.

On \(\mathbb{N}_0\times\mathbb{N}_0\), define the operation:

\[
(a,b)\diamond(c,d)=(a+c,b\cdot d)
\]

The first operation uses addition, and the second operation uses multiplication. This is the product of two monoids, with identity element \((0,1)\).

We check:

\[
(a,b)\diamond(0,1)=(a+0,b\cdot1)=(a,b)
\]

and the other side yields the same result.

## 4. Products of groups

A **group** is a monoid in which every element has an inverse element. If \(G\) and \(H\) are two groups, the direct product:

\[
G\times H
\]

with the coordinate-wise operation is also a group.

If we denote the operation by \(\cdot\), we have:

- The operation is closed because \(g_1g_2\in G\) and \(h_1h_2\in H\).
- The operation is associative because it is associative in each coordinate.
- The identity element is \((e_G,e_H)\).
- The inverse of \((g,h)\) is \((g^{-1},h^{-1})\).

If both \(G\) and \(H\) are commutative, then the product is also commutative. If at least one component is non-commutative, the product is not commutative in general.

### Example: product of two modular additive groups

Denote by \(\mathbb{Z}_n\) the set of residue classes modulo \(n\) with addition modulo \(n\). Consider:

\[
\mathbb{Z}_2\times\mathbb{Z}_3
\]

The elements are the pairs:

\[
(0,0),(0,1),(0,2),(1,0),(1,1),(1,2)
\]

Addition is performed separately modulo each modulus:

\[
(a,b)+(c,d)=((a+c)\bmod2,\ (b+d)\bmod3)
\]

Example:

\[
(1,2)+(1,2)=(0,1)
\]

because \(1+1\equiv0\pmod2\) and \(2+2\equiv1\pmod3\).

The identity element is \((0,0)\). The additive inverse of \((1,2)\) is \((1,1)\), because:

\[
(1,2)+(1,1)=(0,0)
\]

This group has 6 elements. The element \((1,1)\) generates the entire group by repeated addition:

\[
(0,0),(1,1),(0,2),(1,0),(0,1),(1,2)
\]

Hence this product group is a cyclic group, isomorphic to \(\mathbb{Z}_6\).

### A product is not always a cyclic group

Consider \(\mathbb{Z}_2\times\mathbb{Z}_2\). Every non-identity element has order 2:

\[
(1,0)+(1,0)=(0,0)
\]

\[
(0,1)+(0,1)=(0,0)
\]

\[
(1,1)+(1,1)=(0,0)
\]

There is no element of order 4, so there cannot be a single element generating all four elements by repeated addition. Therefore \(\mathbb{Z}_2\times\mathbb{Z}_2\) is not cyclic and is not isomorphic to \(\mathbb{Z}_4\).

## 5. Products of rings and arithmetic operations

A **ring** has two operations, addition and multiplication, satisfying the appropriate laws: addition forms an Abelian group, multiplication is associative, and multiplication distributes over addition.

For two rings \(R,S\), define on \(R\times S\):

\[
(r_1,s_1)+(r_2,s_2)
=(r_1+r_2,\ s_1+s_2)
\]

\[
(r_1,s_1)\cdot(r_2,s_2)
=(r_1r_2,\ s_1s_2)
\]

The ring laws are satisfied coordinate-wise. If each ring has a multiplicative identity, the multiplicative identity of the product is \((1_R,1_S)\); the zero element is \((0_R,0_S)\).

### Product of two integer rings

On \(\mathbb{Z}\times\mathbb{Z}\), add and multiply coordinate-wise:

\[
(a,b)+(c,d)=(a+c,b+d)
\]

\[
(a,b)(c,d)=(ac,bd)
\]

Example:

\[
(2,3)(4,5)=(8,15)
\]

The zero element is \((0,0)\), and the multiplicative identity is \((1,1)\).

### The product of two fields is not necessarily a field

This is an important point when combining structures. If \(R,S\) are two fields, the ring \(R\times S\) has nonzero elements that are not invertible.

For instance:

\[
(1,0)\ne(0,0),\qquad(0,1)\ne(0,0)
\]

yet:

\[
(1,0)(0,1)=(0,0)
\]

Two nonzero elements have product 0, so \(R\times S\) has zero divisors and is not an integral domain, and therefore not a field either.

Thus, not every special property of each component is preserved in the product. One must check the exact definition of the target structure rather than merely inferring that "each component has that property."

## 6. Products of posets and lattices

If \((P,\preceq_P)\) and \((Q,\preceq_Q)\) are two partially ordered sets, we define the product order on \(P\times Q\):

\[
(p_1,q_1)\preceq(p_2,q_2)
\]

if and only if:

\[
p_1\preceq_Pp_2\land q_1\preceq_Qq_2
\]

This is the coordinate-wise order. It is reflexive, antisymmetric, and transitive because the component relations all have those three properties.

### Product of lattices

A **lattice** is a poset in which every pair of elements \(x,y\) has:

- A greatest lower bound (meet), denoted \(x\wedge y\).
- A least upper bound (join), denoted \(x\vee y\).

If \(P,Q\) are lattices, the product \(P\times Q\) is also a lattice with:

\[
(p_1,q_1)\wedge(p_2,q_2)
=(p_1\wedge_Pp_2,\ q_1\wedge_Qq_2)
\]

\[
(p_1,q_1)\vee(p_2,q_2)
=(p_1\vee_Pp_2,\ q_1\vee_Qq_2)
\]

The commutative, associative, idempotent, and absorption laws hold coordinate-wise.

For example, the power set \(\mathcal{P}(U)\) with set inclusion is a lattice:

- Meet is set intersection.
- Join is set union.

The product \(\mathcal{P}(U)\times\mathcal{P}(V)\) has component-wise meet and join:

\[
(X_1,Y_1)\wedge(X_2,Y_2)
=(X_1\cap X_2,\ Y_1\cap Y_2)
\]

\[
(X_1,Y_1)\vee(X_2,Y_2)
=(X_1\cup X_2,\ Y_1\cup Y_2)
\]

## 7. Projections and decomposing product structures

From the product \(A\times B\), we have two projection functions:

\[
\pi_A:A\times B\to A,\qquad \pi_A(a,b)=a
\]

\[
\pi_B:A\times B\to B,\qquad \pi_B(a,b)=b
\]

A projection extracts one component of a tuple. When the components are algebraic structures and the product operation is defined coordinate-wise, projections preserve the corresponding operations. Hence they are **homomorphisms** in the appropriate structures.

Example with an additive group:

\[
\pi_A((a,b)+(c,d))
=\pi_A(a+c,b+d)=a+c
\]

and:

\[
\pi_A(a,b)+\pi_A(c,d)=a+c
\]

The two results are equal, so the projection preserves addition. Similarly for \(\pi_B\).

### Combining two models via a shared input

Suppose \(X\) is an algebraic structure and there are two homomorphisms:

\[
f:X\to A,\qquad g:X\to B
\]

We can construct the function:

\[
h:X\to A\times B,\qquad h(x)=(f(x),g(x))
\]

The function \(h\) is also a homomorphism because operations are performed coordinate-wise:

\[
h(x\star y)=(f(x\star y),g(x\star y))
\]

\[
=(f(x)\star_Af(y),g(x)\star_Bg(y))
=h(x)\star h(y)
\]

This combination allows a single model to simultaneously provide two perspectives or two structured results.

## 8. Distinguishing product, union, and lexicographic order

The following operations should not be confused:

- **Cartesian product:** forms tuples by choosing one element from each set.
- **Set union:** gathers elements belonging to at least one set, without forming tuples.
- **Algebraic product:** uses the Cartesian product as the underlying set and defines operations coordinate-wise.
- **Lexicographic order:** compares tuples by the first differing component; this is not the coordinate-wise product order.

For example, on \(\mathbb{N}_0^2\), the product order gives:

\[
(1,3)\npreceq(2,2)
\]

because the second component \(3\le2\) is false. Under lexicographic order, we still have:

\[
(1,3)<_{\mathrm{lex}}(2,2)
\]

because the first component \(1<2\). The two comparison relations serve different purposes and can yield different conclusions.

## 9. Applications in computer science

### Program state with multiple components

A system state can be modeled by a product:

\[
State=Counter\times PermissionSet\times ConnectionState
\]

A concrete state is:

\[
(counter,\ permissions,\ connection)
\]

Separating state into components helps specify each aspect independently. If updates do not interact, we can define transitions component-wise. If there are dependencies between components, the state is still a product tuple, yet the transition rules must explicitly describe the coordination; one must not assume all updates are independent by default.

### Vectors and multi-field data

An \(n\)-dimensional vector is an element of the product:

\[
\mathbb{R}^n=
\underbrace{\mathbb{R}\times\cdots\times\mathbb{R}}_{n\text{ times}}
\]

Vector addition and scalar multiplication are performed coordinate-wise. In programs, a tuple or record also represents an element of a product of data types:

~~~text
UserState = (isActive, role, retryCount)
~~~

If the three fields belong to the sets Boolean, Role, and Natural, the state set can be modeled by:

\[
Boolean\times Role\times\mathbb{N}_0
\]

This mathematical model clarifies the valid value domain of each field and of the entire state.

### Product of state machines

Two state machines can be combined into one machine whose state is a pair \((s_1,s_2)\). Each transition step of the combined system can:

- Update only the first component.
- Update only the second component.
- Synchronously update both components.

The exact definition of the state transition set determines the behavior of the combined system. The product structure provides the state space; the transition rules describe how the components interact.

### Combining multiple criteria or computations

A function can return a result tuple:

\[
Analyze:Input\to Complexity\times Memory\times Status
\]

The output consists of complexity, memory, and analysis status. Each field has its own value domain, while the entire result is a value in the product of those domains. This modeling style supports API design, type contracts, and result checking.

## 10. Procedure for constructing a product structure

When combining multiple algebraic models, proceed as follows:

1. **Identify underlying sets:** list the sets \(A_1,\ldots,A_n\) and the element type of each set.
2. **Identify the algebraic signature:** explicitly record the operations, constants, and unary operations present in each component.
3. **Check compatibility:** the components must have the same signature shape or a well-defined way to pair operations.
4. **Form the product set:** use tuples with one component from each underlying set.
5. **Define coordinate-wise:** apply the operation of component \(i\) to coordinate \(i\).
6. **Identify distinguished elements:** pair identities, zero elements, or extremal elements coordinate-wise when the structure requires them.
7. **Check the axioms:** prove closure, associativity, commutativity, distributivity, inverses, or lattice laws depending on the structure.
8. **Check non-preserved properties:** do not infer that the product retains every strong property of each component; for instance, the product of two fields is not a field.
9. **Specify interactions between components:** if the model has cross-dependencies, explicitly describe the coordination rules instead of assuming independent updates.

## 11. Common mistakes

- **Taking only the set product without defining operations:** a Cartesian product by itself is not yet an algebraic structure.
- **Using the wrong operation at a coordinate:** the operation must match the underlying set of that coordinate.
- **Forgetting the identity element of the product:** for monoids, the identity must be the tuple consisting of each component's identity.
- **Assuming the product of groups is always cyclic:** \(\mathbb{Z}_2\times\mathbb{Z}_2\) is a non-cyclic example.
- **Assuming the product of fields is always a field:** the product of two nontrivial fields has zero divisors.
- **Confusing projection with embedding:** projection extracts one component; embedding places a component into the product by fixing the other coordinates according to an appropriate rule.
- **Confusing product order with lexicographic order:** one relation requires every coordinate to hold simultaneously; the other prioritizes the first differing coordinate.
- **Assuming system components are independent:** the state set may be a product, yet state transitions can still have cross-dependencies.
- **Failing to check signatures:** incompatible component operations cannot be combined in the manner described.

## 12. Self-check

**Exercise 1.** If \(G,H\) are two groups with identities \(e_G,e_H\) respectively, what is the identity element of \(G\times H\)?

It is \((e_G,e_H)\), because the operation is performed coordinate-wise.

**Exercise 2.** In \(\mathbb{Z}_2\times\mathbb{Z}_3\), compute \((1,2)+(1,2)\).

\[
(1,2)+(1,2)=((1+1)\bmod2,(2+2)\bmod3)=(0,1)
\]

**Exercise 3.** Why is \(\mathbb{Z}_2\times\mathbb{Z}_2\) not cyclic?

Every element other than \((0,0)\) has order 2. There is no element of order 4 to generate the entire four-element group.

**Exercise 4.** Why is the product of two nontrivial fields not a field?

Because \((1,0)\) and \((0,1)\) are both distinct from the zero element, yet their product is \((0,0)\). Hence the product has zero divisors and is not a field.

**Exercise 5.** How are meet and join computed in the product of two lattices?

Computed coordinate-wise:

\[
(p_1,q_1)\wedge(p_2,q_2)
=(p_1\wedge p_2,q_1\wedge q_2)
\]

\[
(p_1,q_1)\vee(p_2,q_2)
=(p_1\vee p_2,q_1\vee q_2)
\]

**Exercise 6.** How can the state set of a system consisting of network state \(N\), user \(U\), and counter \(C\) be written?

\[
State=N\times U\times C
\]

Each state is a tuple \((n,u,c)\). Transition rules must specify which components change and the dependencies among them.

Product structures allow combining multiple sets and operations into a unified model by processing coordinate-wise. They help build vectors, tuples, system states, and larger algebraic structures, while providing a systematic way to check which properties are inherited and which properties require separate examination.
