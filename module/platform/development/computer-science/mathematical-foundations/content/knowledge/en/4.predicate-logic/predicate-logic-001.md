# Predicates, arguments, and domains of discourse

In mathematics and computer science, many statements do not merely talk about a standalone true or false fact. They describe a property of an object or a relation between multiple objects: a number is even, a user owns a document, a vertex is connected to another vertex, or a task depends on a previous task. To represent such statements, predicate logic extends propositional logic with variables, predicates, arguments, and domains of discourse.

The three concepts in the lesson title are closely connected. A **predicate** states the property or relation under consideration. **Arguments** indicate the objects to which that property or relation applies. The **domain of discourse** specifies the objects that can be used as values for variables and arguments. If the domain is ignored or the order of arguments is confused, an expression can be misunderstood even when the individual symbols are all familiar.

This lesson belongs to the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, building the mathematical foundation for learners to reason about correctness, model data and relations, and analyze problems in computer science using precise notation.

## Learning objectives

After this lesson, learners can:

- Distinguish a proposition that already has a truth value from a predicate containing variables.
- Recognize unary, binary, and n-ary predicates; identify the number and order of arguments.
- Distinguish predicates, constants, variables, functions, and arguments of a predicate.
- Identify the domain of discourse and explain why the domain affects the meaning of a formula.
- Describe how an interpretation assigns meaning to predicate, constant, and function symbols.
- Evaluate an atomic formula when the domain, interpretation, and variable values are known.
- Convert several familiar statements about data, users, and graphs into predicate expressions.

## 1. From propositions to predicates

In propositional logic, we work with statements that already have a truth value, such as:

- "7 is a prime number" is a true statement.
- "10 is less than 3" is a false statement.

We can name these statements with symbols P and Q, and then combine them using logical connectives. However, that approach does not reveal the internal structure of the statement. We cannot look at the symbol P to know which number, which property, or which relation between which objects it is talking about.

Predicate logic represents that structure. Consider the statement:

"x is a prime number".

We can write:

\[
Prime(x)
\]

The symbol Prime is the **predicate** and x is the **argument**. This expression says that the object substituted at position x has the prime property. When x is assigned a specific value, the expression can be evaluated as true or false:

\[
Prime(7) \quad\text{true},\qquad Prime(8) \quad\text{false}
\]

Here, Prime(7) and Prime(8) are atomic formulas; they have truth values according to the domain and interpretation in use. Prime is not a numeric function returning a number.

A predicate can represent a property of one object or a relation among multiple objects:

- \(Even(x)\): x is even.
- \(Positive(x)\): x is positive.
- \(GreaterThan(x,y)\): x is greater than y.
- \(Owns(user, document)\): the user owns the document.
- \(DependsOn(taskA, taskB)\): the first task depends on the second task.

When all arguments are specified within a concrete domain of discourse, the atomic formula forms a proposition with a true or false value. Before the variable values are known, it is generally regarded as an open formula.

### 1.1. A predicate is not the name of an object

Let us distinguish three notations:

| Symbol | Role | Interpretation |
|---|---|---|
| \(x\) | Variable | Represents an unspecified object in the domain |
| \(An\) | Constant | Represents a specific object according to the interpretation |
| \(Student(x)\) | Predicate applied to an argument | States that x has the property of being a student |

Student is not the name of a student. It is a symbol for a property. An is not a property; it is a constant used to refer to an object. In an interpretation, the constant An may refer to a specific person, and the formula Student(An) states that this person is a student.

A predicate can be true for many objects, one object, or no object in the domain. Therefore, just looking at the predicate name cannot determine which cases it holds for; its interpretation must be known.

### 1.2. Predicates and functions have different roles

A predicate represents a property or relation and, when applied to all its arguments, produces a formula with a true or false value. A function takes arguments and returns an object in the domain.

For example:

- \(Parent(x,y)\): x is a parent of y. This is a binary predicate.
- \(MotherOf(x)\): the mother of x. This is a unary function if its result is an object.

We can express the corresponding relation by:

\[
Parent(MotherOf(x),x)
\]

This expression states that the object returned by the function MotherOf stands in the Parent relation with x. A function is not evaluated to true or false; it is evaluated to an object. The predicate is the component that forms a statement to check for truth or falsity.

In programs, one can associate a function with an operation that returns a value and a predicate with a check condition. This is only an analogy of roles; the mathematical semantics of functions and predicates must be specified in the interpretation.

## 2. Arguments and the number of arguments

The number of arguments a predicate takes is called its **arity**. Arity is part of the syntactic structure, letting us know how many objects must be supplied each time the predicate is used.

### 2.1. Unary predicates

A unary predicate describes a property of a single object:

\[
Student(x),\quad Prime(n),\quad Active(user)
\]

For example, with the domain of integers:

- \(Even(4)\) is true.
- \(Even(5)\) is false.

In a user model, \(Active(u)\) can represent that account u is active. Unary predicates often correspond to a filter condition or a record attribute.

### 2.2. Binary predicates

A binary predicate describes a relation between two objects:

\[
LessThan(x,y),\quad Owns(u,d),\quad Connected(u,v)
\]

For instance, if LessThan represents the less-than relation on integers:

\[
LessThan(3,8) \quad\text{true}
\]

but:

\[
LessThan(8,3) \quad\text{false}
\]

Argument order matters. In the relation Owns(user, document), the first argument is understood as the user, and the second argument as the document. Swapping to Owns(document, user) changes the meaning and may not match the object types of the relation.

Some relations are symmetric, but not every binary predicate can be assumed to be so. If Connected represents an undirected connection, Connected(a,b) can be equivalent to Connected(b,a). If Follows represents account a following account b, then Follows(a,b) does not automatically imply Follows(b,a).

### 2.3. Multi-argument predicates

A predicate can take three or more arguments when a fact requires multiple components to describe:

\[
Assigned(employee, project, role)
\]

This expression can state that an employee is assigned to a project in a specific role. If we only write Assigned(employee, project), we lose the role information and the model no longer fully represents the original fact.

Other examples:

- \(Enrolled(student, course, semester)\): a student is enrolled in a course during a semester.
- \(Scheduled(room, course, timeSlot)\): a room is scheduled for a course in a time slot.
- \(Transfer(fromAccount, toAccount, amount)\): a transaction transfers an amount of money between two accounts.

Arity reflects the number of components needed to describe the relation. In model design, arity should be chosen based on the meaning of the data, avoiding adding arguments without a clear role or merging different kinds of information into one argument.

### 2.4. Ordered arguments and object types

An n-ary predicate is interpreted as a relation over ordered n-tuples of objects. Hence, the order of argument positions is important.

For example, define:

\[
OlderThan(x,y)
\]

with the meaning "x is older than y". If An is 30 years old and Binh is 24 years old, OlderThan(An,Binh) is true, whereas OlderThan(Binh,An) is false.

In some problems, argument positions also have their own type domains. For instance:

\[
CanRead(user, document)
\]

the first argument must be a user, and the second argument must be a document. A formula CanRead(document, user) is invalid according to the intended meaning, even though textually it still has two arguments.

Classical predicate logic is usually presented with a single common domain of objects. When types need to be distinguished, one can:

- Use type predicates such as User(x), Document(x), Role(x) within a common domain.
- Use many-sorted logic, in which variables of each kind are drawn from the corresponding domain, for example a user domain, a document domain, and a role domain.

Explicitly specifying argument types makes the model easier to read and avoids nonsensical formulas such as placing a document in a position meant for a user.

## 3. Domain of discourse

The **domain of discourse** (usually denoted D) is the set of objects from which variables can take values in a model. The domain tells us whether we are talking about all integers, the users of a system, the vertices of a graph, or a specific group of objects.

In the standard semantics of classical predicate logic, the domain of discourse is assumed to be non-empty. This ensures that quantifiers are interpreted over at least one object. When building a model for an application, it is necessary to clearly state which domain is being considered and the assumptions about that domain.

### 3.1. Same formula, different domains can yield different results

Consider the formula:

\[
\exists x\;(x < 0)
\]

If the domain D is the set of integers \(\mathbb{Z}\), the formula is true because there exists a negative integer, such as -1.

If the domain D is the set of natural numbers \(\mathbb{N}=\{0,1,2,\ldots\}\), the formula is false because no natural number is less than 0.

The symbols in the formula do not change. The result changes because the domain of objects used to evaluate the formula changes. Therefore, a quantified statement cannot be fully understood without knowing which domain the quantifiers range over.

Another example is:

\[
\forall x\;(x^2 \geq 0)
\]

This statement is true over both integers and real numbers. Although the result in this example does not change, the domain is still part of the model and can determine other statements.

### 3.2. Finite domains and infinite domains

A finite domain has a finite number of objects and can be listed in small examples:

\[
D = \{An, Binh, Chi\}
\]

An infinite domain has infinitely many objects, such as:

\[
D = \mathbb{Z}
\]

With a finite domain, we can check a predicate by inspecting each object or each tuple of objects one by one. With an infinite domain, it is not always possible to enumerate all cases; we need mathematical reasoning or the structure of the domain.

In software systems, the domain is often the set of records existing at a given time. When data changes, the domain can change accordingly. For example, the user domain might be all accounts managed in an organization. If a query only cares about active users, one can define a narrower domain or keep the common domain and use the predicate Active(u) to filter.

### 3.3. Common domain and typed domains

There are two common ways to model kinds of objects.

**A single common domain:** all objects are placed in the same domain D. Unary predicates identify the kind of each object:

\[
User(u),\quad Document(d),\quad Role(r)
\]

Relations connect them:

\[
HasRole(u,r),\quad Owns(u,d),\quad CanRead(u,d)
\]

A formula can be written:

\[
\forall u\forall d\;((User(u)\land Document(d)\land Owns(u,d))
\rightarrow CanRead(u,d))
\]

Meaning: for all objects u and d in the common domain, if u is a user, d is a document, and u owns d, then u can read d.

**Multiple typed domains:** each variable is defined from the appropriate domain. For example \(u \in D_{user}\), \(d \in D_{document}\), \(r \in D_{role}\). Then we do not need to repeat the conditions User(u), Document(d), Role(r) just to specify the type of the variable.

Both approaches can model the same situation. The choice depends on the notation system and the level of clarity needed. When using single-domain predicate logic, type predicates often help define the subdomain of each kind of object.

## 4. Interpretation: assigning meaning to symbols

A formula is written in formal syntax, but syntax by itself does not tell us which objects the symbols are referring to. An **interpretation** provides meaning for the symbols within a domain.

An interpretation in predicate logic usually consists of:

- A non-empty domain of objects D.
- Each constant is assigned an object belonging to D.
- Each n-ary function symbol is assigned a function from \(D^n\) to D.
- Each n-ary predicate symbol is assigned a relation, that is, a subset of \(D^n\).

The symbol for an interpretation is usually written \(\mathcal{I}\) or I. We can think of I as a set of rules telling us which mathematical data each formal symbol corresponds to.

### 4.1. Interpreting a unary predicate

Suppose the domain is:

\[
D = \{An, Binh, Chi\}
\]

And the predicate Student(x) is interpreted as the set:

\[
Student^{\mathcal{I}} = \{An, Chi\}
\]

The notation \(Student^{\mathcal{I}}\) is the extension of the predicate Student in interpretation I. It consists of the objects that make the predicate true.

Therefore:

- Student(An) is true because An belongs to the interpreted set of Student.
- Student(Chi) is true because Chi belongs to the interpreted set of Student.
- Student(Binh) is false because Binh does not belong to that set.

The predicate Student does not contain the list of students by itself. It is the interpretation that determines which objects satisfy the Student property in the model under consideration.

### 4.2. Interpreting a binary predicate

Still using the domain \(D=\{An,Binh,Chi\}\). Suppose Follows(x,y) is interpreted as the relation:

\[
Follows^{\mathcal{I}} =
\{(An,Binh),(An,Chi),(Chi,Binh)\}
\]

Then:

- Follows(An,Binh) is true.
- Follows(Chi,Binh) is true.
- Follows(Binh,An) is false.

A relation is represented by a set of ordered pairs. If a pair appears in the set, the corresponding atomic formula is true; if the pair does not appear, the formula is false. If an application model allows multiple kinds of relations, each predicate symbol has its own set of pairs.

### 4.3. Interpreting constants and functions

Suppose the domain D is the set of employees in an organization:

- The constant manager is interpreted as the object that is the specific manager.
- The function ManagerOf(x) is interpreted as a rule returning the direct manager of employee x.
- The predicate Manages(x,y) is interpreted as the set of pairs where x manages y.

If ManagerOf(An) returns Binh, then the formula Manages(Binh,An) can be true according to the interpreted relation. A function returns an object; a predicate asserts a relation between objects.

For an n-ary function, every valid n-tuple of arguments in the domain must be mapped to a value in the domain according to the definition of a function in classical predicate logic. If a problem has "undefined" or "no value" cases, they must be modeled separately, for example by adding a special object or using a logical system that allows partial functions.

### 4.4. Extension and intension

Two useful ways to view a predicate:

- **Intension:** the meaning or condition used to explain the property, such as "is an actively enrolled student".
- **Extension:** the set of objects or tuples of objects that make the predicate true in a specific interpretation.

In a mathematical model, the extension is the object used directly to determine truth values. The intension helps humans understand why elements belong to that set. Two interpretations can use the same predicate name yet have different extensions if the data or rules of the models differ.

For example, Student(x) in system A might include those registered for the current semester; in system B, it might include everyone with a student record, including those on leave of absence. Without describing the rule, two parties might use the same symbol while understanding it differently.

## 5. Evaluating atomic formulas

An atomic formula has the form:

\[
P(t_1,t_2,\ldots,t_n)
\]

Where P is an n-ary predicate symbol, and \(t_1,\ldots,t_n\) are terms. A term can be a variable, a constant, or a function expression built from other terms.

To evaluate the formula, one must:

1. Determine the domain D.
2. Determine the interpretation of symbol P, and of the constants and functions appearing in the formula.
3. Determine the values of the variables if the formula has free variables.
4. Compute the value of each term to know the object at each argument position.
5. Check whether the resulting tuple of objects belongs to the relation interpreted for P.

For example, with:

\[
D=\{1,2,3,4\}
\]

and the interpretation:

\[
LessThan^{\mathcal{I}}=\{(1,2),(1,3),(1,4),(2,3),(2,4),(3,4)\}
\]

We have:

- LessThan(1,3) is true because (1,3) belongs to the relation.
- LessThan(3,1) is false because (3,1) does not belong to the relation.
- LessThan(2,4) is true because (2,4) belongs to the relation.

This example shows that evaluating a binary predicate means checking an ordered pair in a relation, not just checking whether two values appear together somewhere.

## 6. Free variables, bound variables, and closed sentences

Predicates are often used with variables. When a formula contains a variable not yet bound by a quantifier, its truth value still depends on how values are assigned to the variable.

For example:

\[
Prime(x)
\]

This expression has a free variable x. If x is assigned 7, the formula is true; if x is assigned 8, the formula is false.

When a quantifier is added:

\[
\forall x\in\mathbb{N},\; Prime(x)\rightarrow x\geq 2
\]

the variable x is bound by the universal quantifier. The formula no longer depends on an arbitrary external value of x; it asserts the statement for every element in the specified domain.

A formula with no free variables is called a **closed sentence** (closed formula or sentence). In a given interpretation, a closed sentence has a definite truth value. A formula with free variables is usually evaluated relative to a variable assignment.

For example:

| Formula | Free variables | Status |
|---|---|---|
| \(Even(x)\) | x | Open formula |
| \(\forall x\;Even(x)\) | None | Closed sentence |
| \(\exists y\;Owns(x,y)\) | x | Open formula |
| \(\forall x\exists y\;Owns(x,y)\) | None | Closed sentence |

Note that a quantifier only binds variables within its scope. In \(\exists y\;Owns(x,y)\), y is bound while x remains free. This distinction helps avoid confusing a formula that only talks about a specific object with a formula that asserts something for the entire domain.

## 7. Predicates in computer science models

Predicate logic is a tool for describing data and relations at an abstract level. It does not depend on a specific programming language or database management system.

### 7.1. User and access-control model

Suppose a system has object types User, Document, and Role. We can use the predicates:

| Predicate | Arity | Meaning |
|---|---:|---|
| \(User(u)\) | 1 | u is a user |
| \(Document(d)\) | 1 | d is a document |
| \(Role(r)\) | 1 | r is a role |
| \(HasRole(u,r)\) | 2 | u is assigned role r |
| \(Owns(u,d)\) | 2 | u owns document d |
| \(CanRead(u,d)\) | 2 | u has permission to read document d |

A simple rule can be written:

\[
\forall u\forall d\;((User(u)\land Document(d)\land Owns(u,d))
\rightarrow CanRead(u,d))
\]

This rule expresses that every user who owns a document has permission to read that document. If the system has additional rules such as public documents or role-based permissions, we can add the corresponding conditions.

In this model, User and Document are unary type predicates; Owns and CanRead are binary relations. The arguments are placed in an agreed order, helping the reader clearly understand who owns or has permission over which document.

### 7.2. Graph model

A graph can be described using a domain of vertices and a binary predicate Edge(x,y):

\[
Vertex(v),\qquad Edge(u,v)
\]

Vertex(v) says that v is a vertex. Edge(u,v) says that there is an edge from u to v. For a directed graph, the order of u, v indicates the edge direction. For an undirected graph, the relation can be modeled as symmetric:

\[
\forall u\forall v\;(Edge(u,v)\leftrightarrow Edge(v,u))
\]

If we want to represent an undirected graph using a set of unordered edges, we can also define an edge as an unordered pair. When using a binary predicate formula, the symmetric interpretation is often more convenient.

The relation of having a path between two vertices can be named Reachable(u,v). It is a different relation from Edge(u,v): two vertices can be reachable through multiple intermediate edges even when there is no direct edge connecting them. This distinction is very useful when describing search algorithms.

### 7.3. Task dependency model

In a software build pipeline, we can define:

- Task(t): t is a task.
- DependsOn(t1,t2): t1 depends on t2.
- Completed(t): t is completed.

The condition for a task to be allowed to start can be expressed as:

\[
\forall t\;(Task(t)\rightarrow
(\,Ready(t)\leftrightarrow
\forall p(DependsOn(t,p)\rightarrow Completed(p))\,))
\]

This expression describes that Ready(t) is true when every task that t depends on has completed. If a task has no dependencies, the inner universal statement is true by the convention of classical logic, because no element violates the condition. Therefore, a task with no dependencies can be ready as soon as other system conditions allow.

This model shows that predicates help express general rules across many objects. When implementing, the system can use data tables, adjacency lists, or task states to check that rule.

### 7.4. Connection to databases

A relation in a data model can be viewed as a set of tuples. For example, an ENROLLMENT table with columns student_id, course_id, and semester can be modeled with a ternary predicate:

\[
Enrolled(student, course, semester)
\]

Each valid row in the table corresponds to a tuple belonging to the interpreted relation for Enrolled. A data-filtering query can correspond to selecting tuples that satisfy a predicate; table joins often correspond to combining relations over shared attributes.

This is a connection at the modeling level. SQL has its own rules for NULL values, three-valued logic in certain expressions, and how result sets are handled; therefore, one should not assume every operational detail of SQL matches two-valued classical predicate logic identically.

## 8. Process for constructing a well-defined predicate

When turning a natural-language requirement into a predicate formula, clarify the following steps:

1. **Identify the objects being discussed.** List the types of objects such as users, documents, roles, tasks, or vertices.
2. **Choose the domain of discourse.** Determine which domain variables take values from and whether the domain includes all states or only a subgroup.
3. **Identify properties and relations.** If the statement talks about one object, consider a unary predicate; if it talks about a relation among multiple objects, choose the appropriate arity.
4. **Name and document the meaning.** Predicate names should reflect the property or relation; clearly describe the meaning of each argument position.
5. **Check arity and types.** Every use of a predicate must have the right number of arguments and each argument must belong to the right type.
6. **Specify the interpretation.** Clearly state which objects or tuples of objects make the predicate true.
7. **Test the formula with examples.** Try a true case, a false case, and an edge case to uncover ambiguous interpretations.

For example, the requirement "employee A manages employee B" should not simply be written with a generic name like Relation(A,B). A clearer expression is Manages(A,B), accompanied by the definition that both A and B belong to the employee domain, the first argument is the manager, and the second argument is the managed employee.

If the requirement changes to "A manages B on project P", one must decide whether the project is part of the relation. If so, use the ternary predicate Manages(A,B,P). The representation must preserve the components that alter the meaning of the fact.

## 9. Common misconceptions

**Treating a predicate as a proposition that already has a truth value.** \(Even(x)\) does not yet have a fixed truth value if x has not been assigned or bound by a quantifier. Only when x is replaced by a value in the domain can we evaluate the formula.

**Ignoring the domain of discourse.** Quantified statements depend on the domain. The formula \(\exists x(x<0)\) is true over integers but false over non-negative natural numbers.

**Confusing predicates with functions.** \(Parent(x,y)\) checks a relation and produces a true or false value. \(ParentOf(x)\), if defined as a function, returns an object. These two roles should not be mixed up.

**Swapping argument order.** Owns(user, document) and Owns(document, user) do not have the same meaning. Define the argument order as soon as the predicate is introduced.

**Not specifying arity.** Using the same predicate name sometimes with one argument and sometimes with two arguments makes the model hard to understand. Keep arity consistent.

**Using a single domain while forgetting object types.** If the domain contains users and documents, the formula needs to clearly identify which variable is a user and which variable is a document, via type predicates or a many-sorted system.

**Confusing a symbol with its extension.** Student is the predicate name; \(Student^{\mathcal{I}}\) is the set of objects that make the predicate true in interpretation I. Two models can interpret the same symbol using different sets.

**Assuming every relation is symmetric.** Undirected connections can be symmetric, but relations like following, owning, managing, or depending are usually directed. Symmetry must be determined from the meaning of the model.

## 10. Self-check exercises

### Exercise 1: Identify roles

Given the expression:

\[
GreaterThan(score, threshold)
\]

Identify the predicate, arity, and arguments.

**Answer:** GreaterThan is a binary predicate; score and threshold are the two arguments. If score and threshold are variables, then the truth value depends on the values assigned to them and the interpretation of GreaterThan.

### Exercise 2: Identify the domain

Consider the formula \(\exists x(x<0)\). Is the formula true or false if the domain is:

- The integers.
- The non-negative natural numbers.

**Answer:** True over the integers because there exist negative integers; false over the non-negative natural numbers because the domain has no element less than 0.

### Exercise 3: Argument order

Define Follows(a,b) as "a follows b". If account Mai follows account Nam but Nam does not follow Mai, state which formula is true.

**Answer:** Follows(Mai,Nam) is true; Follows(Nam,Mai) is false. The following relation is not symmetric by default.

### Exercise 4: Choose arity

A record indicates which employee is assigned to which project and holds which role. What arity predicate should be used?

**Answer:** A ternary predicate such as Assigned(employee, project, role), because the fact requires three components to be fully specified.

### Exercise 5: Predicate interpretation

Given domain \(D=\{A,B,C\}\) and:

\[
Connected^{\mathcal{I}}=\{(A,B),(B,C)\}
\]

Evaluate Connected(A,B), Connected(B,A), and Connected(B,C).

**Answer:** Connected(A,B) is true; Connected(B,A) is false; Connected(B,C) is true. The given relation is a set of ordered pairs.

### Exercise 6: Distinguish predicate and function

Explain the difference between ReportsTo(employee, manager) and ManagerOf(employee).

**Answer:** ReportsTo is a binary predicate checking the relation between an employee and a manager. ManagerOf is a unary function if it returns the object that is the manager of the employee.

## Conclusion

Predicates provide a way to represent properties and relations; arguments identify the objects participating in a statement; the domain of discourse defines the range of objects under consideration. An interpretation assigns concrete meaning to symbols, enabling atomic formulas to be evaluated as true or false. By clearly specifying arity, argument order and types, and the domain of discourse, learners can describe data, access rights, graphs, and task dependencies in a consistent mathematical language. This is the foundation for continuing to study quantifiers, relations, proofs, and correctness specifications in computer science.
