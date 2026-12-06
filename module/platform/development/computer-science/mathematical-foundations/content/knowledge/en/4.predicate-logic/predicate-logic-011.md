# Applying predicates to contracts, queries, and data invariants

Predicate logic extends propositional logic by talking about objects, properties of objects, and relations among multiple objects. With variables, predicates, and quantifiers, we can describe requirements such as "every account has a non-negative balance", "there exists an unpaid order", or "each order must reference an existing customer".

In computer science, such statements appear in function contracts, database queries, integrity constraints, and data quality checks. This lesson presents how to model them using predicate logic, convert between natural-language statements and formal expressions, and then relate them to SQL and program specifications.

## 1. Predicates describing objects and properties

A **predicate** is an expression with variables, representing a property or relation. When variables are replaced by concrete objects, the predicate becomes a proposition with a true or false value.

For example:

- \(Employee(x)\): \(x\) is an employee.
- \(Active(x)\): the account of \(x\) is active.
- \(GreaterThan(x,y)\): \(x\) is greater than \(y\).
- \(Owns(x,a)\): person \(x\) owns account \(a\).

With the predicate \(Employee(x)\), if \(x\) is replaced by employee ID 102, we obtain a concrete proposition. If \(x\) is not yet specified or not yet bound by a quantifier, the expression still contains a free variable.

### Free variables and bound variables

In the formula:

\[
Employee(x)\land Salary(x)>0
\]

the variable \(x\) is a free variable. The formula indicates the condition to check for an object \(x\), but does not yet state whether the formula holds for all objects or just some object.

When we write:

\[
\forall x,\ Employee(x)\Rightarrow Salary(x)>0
\]

variable \(x\) is bound by the quantifier \(\forall\). The formula asserts that every employee has a positive salary.

When we write:

\[
\exists x,\ Employee(x)\land Salary(x)>0
\]

we assert that there exists at least one employee with a positive salary.

Quantifier scope is very important. In:

\[
\forall x\in A,\ P(x)\land Q(x)
\]

both \(P(x)\) and \(Q(x)\) must hold for every element of \(A\). Whereas:

\[
(\forall x\in A,\ P(x))\land Q(y)
\]

only binds \(x\); variable \(y\) remains free unless bound by another quantifier.

## 2. Modeling requirements with quantifiers

The two basic quantifiers are:

- \(\forall x\in A,\ P(x)\): every element belonging to set \(A\) satisfies predicate \(P\).
- \(\exists x\in A,\ P(x)\): at least one element belonging to set \(A\) satisfies predicate \(P\).

When describing a system, clearly specify the set of objects to which the quantifier applies. For example, the sentence "every order has a customer" does not mean every object in the system must be an order. The quantifier domain here is the set of orders.

### Condition for all objects

Suppose \(Customer(c)\) denotes that \(c\) is a customer and \(HasEmail(c)\) denotes that the customer has a valid email address. The requirement "every customer has a valid email" is written:

\[
\forall c,\ Customer(c)\Rightarrow HasEmail(c)
\]

Implication is used because we only want to apply the requirement to objects that are customers. For an object that is not a customer, the antecedent \(Customer(c)\) is false, so the formula does not impose the email property on that object.

### Existence condition

The requirement "there is at least one active customer" is written:

\[
\exists c,\ Customer(c)\land Active(c)
\]

Here conjunction is used because the same object \(c\) must both be a customer and be active.

### Combining conditions and negation

The requirement "there are no unpaid orders" can be written:

\[
\neg\exists o,\ Order(o)\land Unpaid(o)
\]

Equivalent to:

\[
\forall o,\ Order(o)\Rightarrow\neg Unpaid(o)
\]

Both notations express the same requirement: there does not exist an order belonging to the set of orders whose status is unpaid.

## 3. Predicates in program contracts

A **program contract** describes the condition the caller must guarantee and what the function commits to after execution. A contract usually has:

- **Precondition:** the condition that must be true before calling the function.
- **Postcondition:** the condition that must be true after the function finishes within its committed scope.
- **Invariant:** a property that must be maintained in a state or throughout processing.

These conditions can be expressed using predicates over parameters, the before-state, and the after-state.

### Example: withdrawing money from an account

Consider the operation \(Withdraw(a,m)\), where \(a\) is an account and \(m\) is the amount to withdraw. Let \(Balance(a)\) be the current balance.

The precondition can be:

\[
AccountExists(a)
\land m>0
\land m\le Balance(a)
\]

It requires that the account exists, the withdrawal amount is positive, and it does not exceed the balance.

If the operation completes successfully, the postcondition can be:

\[
Balance'(a)=Balance(a)-m
\land Balance'(a)\ge 0
\]

The notation \(Balance'\) denotes the state after the operation; \(Balance\) denotes the state before the operation. The two expressions distinguish the input data from the data after the update.

A contract can be described using a Hoare triple:

\[
\{P\}\ C\ \{Q\}
\]

Where \(P\) is the precondition, \(C\) is the statement or function executed, and \(Q\) is the postcondition. The basic interpretation of partial correctness is: if \(P\) is true before running \(C\), and \(C\) terminates, then \(Q\) is true after running.

If we need to prove the program always terminates, an argument about termination must be added; a Hoare triple in the sense of partial correctness alone does not guarantee that.

### State invariants

Suppose an e-wallet management system requires the balance of every account to always remain non-negative. The invariant can be described as:

\[
\forall a,\ Account(a)\Rightarrow Balance(a)\ge 0
\]

Every operation that modifies balances needs to preserve this property. For the withdrawal operation, the precondition \(m\le Balance(a)\) and the update rule \(Balance'(a)=Balance(a)-m\) allow deducing that the balance after the operation is non-negative.

In a system with concurrent transactions, it must be ensured that checking the precondition and updating the balance are performed atomically or with appropriate synchronization. If two transactions both read an old balance and then both update it, reasoning based on individual states alone may no longer hold for the actual state.

### Contracts with datasets

A function sorting array \(A\) can be described by:

**Precondition:** \(A\) is a finite sequence of comparable numbers.

**Postcondition:** the resulting array \(B\) is sorted in non-decreasing order and contains the exact elements of \(A\), including multiplicities:

\[
\forall i,\ 0\le i<|B|-1\Rightarrow B[i]\le B[i+1]
\]

At the same time:

\[
Multiset(B)=Multiset(A)
\]

The first condition only checks ordering. The second condition ensures the function does not lose, add, or change the occurrence count of any element. An array of all zeros may already be sorted, yet it is still not a valid result if the input had non-zero values.

## 4. Predicates in database queries

In a relational database, each table represents a relation consisting of rows. A query condition can be viewed as a predicate applied to individual rows or to related rows.

For example, the Customer table has attributes customer_id, name, active; the Orders table has order_id, customer_id, status, total. The predicate:

\[
Customer(c)\land Active(c)
\]

selects active customers. The predicate:

\[
Order(o)\land o.total>1000000
\]

selects orders with a total amount greater than 1,000,000.

### Filtering rows with WHERE

The following query retrieves orders with a total amount greater than 1,000,000:

~~~sql
SELECT order_id, customer_id, total
FROM Orders
WHERE total > 1000000;
~~~

The condition in WHERE is evaluated on each row. Logically, the query retains rows for which the condition predicate evaluates to TRUE.

### Checking existence with EXISTS

To find customers who have at least one order, one can use:

~~~sql
SELECT c.customer_id, c.name
FROM Customer AS c
WHERE EXISTS (
    SELECT 1
    FROM Orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

EXISTS corresponds to the existential quantifier: the subquery must return at least one row satisfying the condition linking to the current customer.

### Checking non-existence with NOT EXISTS

To find customers who have no unpaid orders:

~~~sql
SELECT c.customer_id, c.name
FROM Customer AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM Orders AS o
    WHERE o.customer_id = c.customer_id
      AND (o.status <> 'PAID' OR o.status IS NULL)
);
~~~

The condition inside the subquery identifies an order not yet confirmed as paid, including when the status has no value yet. NOT EXISTS selects customers who have no order rows satisfying that condition.

This is a way of expressing the requirement:

\[
\forall o,\ OrderOf(c,o)\Rightarrow Paid(o)
\]

by negating the existence of a counterexample:

\[
\neg\exists o,\ OrderOf(c,o)\land\neg Paid(o)
\]

If the requirement also demands that the customer has at least one order, a separate EXISTS condition must be added. Without adding it, a customer who has never placed an order still satisfies the proposition "has no unpaid orders". This is a consequence of vacuous truth: a universal proposition over an empty set is considered true.

## 5. Data properties as predicates

Data quality rules can often be expressed using predicates and quantifiers. Writing them clearly helps specify which data is accepted and how to check for violations.

### Value domain and requiredness

Suppose every employee must have an age between 18 and 65. The condition is:

\[
\forall e,\ Employee(e)\Rightarrow(18\le Age(e)\le 65)
\]

If age is required to be present, a condition must be added that the Age attribute is defined. In databases, checking the value domain and checking NULL are two separate requirements.

### Key uniqueness

A customer ID must uniquely identify a customer. One can write:

\[
\forall c_1,c_2,\quad
(Customer(c_1)\land Customer(c_2)
\land Id(c_1)=Id(c_2))
\Rightarrow c_1=c_2
\]

This condition prevents two distinct customers from sharing the same identifier.

### Referential integrity

Each order must reference an existing customer:

\[
\forall o,\ Order(o)\Rightarrow
\exists c,\ Customer(c)\land CustomerId(o)=Id(c)
\]

In relational databases, foreign keys are commonly used to enforce this type of constraint.

### Cross-attribute consistency

An invoice may require the total amount to equal the sum of its line items:

\[
\forall i,\ Invoice(i)\Rightarrow
Total(i)=\sum_{l\in Lines(i)} Amount(l)
\]

This is a cross-row property: it cannot be checked simply by inspecting a single data cell independently. The system needs to sum the related line items and compare against the total stored on the invoice.

### Properties of sequences and datasets

Some other common requirements:

- Every element of the array is non-negative: \(\forall i,\ ValidIndex(i)\Rightarrow A[i]\ge 0\).
- The array is sorted non-decreasingly: \(\forall i,\ 0\le i<|A|-1\Rightarrow A[i]\le A[i+1]\).
- No two distinct records share the same key: \(\forall r_1,r_2,\ Key(r_1)=Key(r_2)\Rightarrow r_1=r_2\).
- Every reference points to an existing object: \(\forall r,\ Ref(r,x)\Rightarrow Exists(x)\).

These statements are specifications usable in testing, data validation, invariant checking, and proving algorithm correctness.

## 6. Converting between predicate logic and SQL

Some common conversion patterns:

| Natural requirement | Logical form | Expression in SQL |
|---|---|---|
| At least one row satisfies the condition | \(\exists x,\ P(x)\) | EXISTS (subquery) |
| No row satisfies the condition | \(\neg\exists x,\ P(x)\) | NOT EXISTS (subquery) |
| Every row satisfies the condition | \(\forall x,\ P(x)\) | NOT EXISTS counterexample row |
| Filtering individual rows by property | \(P(x)\) | WHERE predicate |
| Value is required to exist | Defined(x) | NOT NULL or corresponding check |

### Expressing "all" by searching for counterexamples

SQL is usually convenient when expressing the existential quantifier. To express "every row satisfies \(P\)", we can check whether there is any row that does not satisfy \(P\). If no counterexample row exists, the universal requirement is satisfied.

For example, every order of a customer must have a positive total:

\[
\forall o,\ OrderOf(c,o)\Rightarrow Total(o)>0
\]

We can query customers who have no violating orders:

~~~sql
SELECT c.customer_id
FROM Customer AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM Orders AS o
    WHERE o.customer_id = c.customer_id
      AND (o.total <= 0 OR o.total IS NULL)
);
~~~

The condition OR o.total IS NULL is added because a missing value does not prove a positive total. If the business rule requires the customer to have orders, add EXISTS to exclude customers without orders.

### Notes on NULL and three-valued logic in SQL

Classical predicate logic uses only TRUE and FALSE. SQL also has UNKNOWN when a comparison involves NULL without using a NULL-checking operator. Therefore:

- WHERE only keeps rows whose condition evaluates to TRUE; both FALSE and UNKNOWN are excluded.
- The expression total > 0 does not verify a row whose total is NULL.
- A CHECK constraint in SQL usually does not reject a row merely because the check expression evaluates to UNKNOWN. If an attribute is required to have a value, NOT NULL must be combined with CHECK.
- One should not treat NULL as the number 0 or an empty string; check using IS NULL or IS NOT NULL.

For example, a valid age constraint needs both conditions if age is required:

~~~sql
age INTEGER NOT NULL CHECK (age >= 18 AND age <= 65)
~~~

Specific rules regarding NULL and UNIQUE can differ across database management systems. During implementation, cross-check the behavior of the DBMS in use against the business requirement.

## 7. Process for designing and checking a predicate

When turning a requirement into a contract, query, or data constraint, follow this sequence:

1. **Identify objects:** is the requirement talking about accounts, customers, orders, data rows, or program states?
2. **Set the domain of discourse:** specify the set of objects and value types of each variable.
3. **Name predicates:** each property or relation should have a clear name and meaning.
4. **Choose quantifiers:** determine whether the requirement applies to all objects or only needs one object to exist.
5. **Combine conditions:** use \(\land,\lor,\neg,\Rightarrow\) and parentheses with proper scope.
6. **Identify states:** for contracts, distinguish values before and after the operation; for data, identify which attributes can be missing.
7. **Translate into checking mechanisms:** use assertions, tests, WHERE, EXISTS, NOT EXISTS, CHECK, NOT NULL, or foreign keys depending on the type of requirement.
8. **Test edge cases:** check empty sets, NULL values, duplicate records, non-existent references, and concurrent states if applicable.

A good predicate needs a clear domain, clear variables, clear quantifier scope, and must be checkable. If any of these elements is missing, the same natural sentence can be interpreted into multiple different conditions.

## 8. Common mistakes

- **Forgetting the quantifier domain:** writing "for all \(x\)" without specifying which set of objects \(x\) belongs to.
- **Misusing implication:** a requirement only applying to employees written as a condition for all objects.
- **Confusing exists with for all:** having one valid record does not prove all records are valid.
- **Omitting the existence condition:** a query for "all orders are paid" might still select customers who have no orders yet.
- **Overlooking free variables:** a formula that has not bound all variables may not yet be a complete proposition.
- **Not distinguishing before and after states:** postconditions must properly reference data after the operation.
- **Treating NULL as FALSE or 0:** SQL has the UNKNOWN value and its own evaluation rules.
- **Checking only column by column:** some constraints require comparing multiple rows or multiple tables.
- **Forgetting concurrency:** a condition true when checked in isolation may no longer hold after concurrent updates.

## 9. Self-check

**Exercise 1.** Write in predicate logic the requirement "every order belongs to an existing customer".

Let \(Order(o)\) be \(o\) is an order, \(Customer(c)\) be \(c\) is a customer. Then:

\[
\forall o,\ Order(o)\Rightarrow
\exists c,\ Customer(c)\land CustomerId(o)=Id(c)
\]

**Exercise 2.** Write the requirement "there is at least one active employee".

\[
\exists e,\ Employee(e)\land Active(e)
\]

**Exercise 3.** A query uses NOT EXISTS to find customers who have no overdue invoices. Will customers who have never had an invoice appear in the result?

Yes, if the query does not have an additional EXISTS condition requiring at least one invoice. Having no overdue invoices is true for customers without invoices, by vacuous truth of the universal quantifier.

**Exercise 4.** Why does an age constraint need NOT NULL if age is required?

Because comparisons with NULL can evaluate to UNKNOWN; a CHECK constraint may not reject the UNKNOWN case. NOT NULL guarantees the attribute must have a value, while CHECK validates the value domain.

**Exercise 5.** State the postcondition for the operation of increasing account \(a\)'s balance by \(m\), given \(m>0\).

A basic postcondition is:

\[
Balance'(a)=Balance(a)+m
\]

If the system has a maximum balance limit \(M\), the precondition needs to add \(Balance(a)+m\le M\), and the postcondition can assert \(Balance'(a)\le M\).

Predicate logic helps express requirements about individual objects and entire datasets using formulas that can be analyzed. When predicates, quantifiers, and variable scope are used consistently, we can design clear program contracts, write accurate queries, and systematically verify data integrity.
