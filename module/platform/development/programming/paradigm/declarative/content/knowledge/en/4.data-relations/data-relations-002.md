# Relations, Tuples, Attributes, and Domains

In declarative programming, a program typically describes the conditions that data must satisfy or the result set to be retrieved. To do that, one must first understand what units data is organized into and how relationships among those units are represented.

The relational model provides a clear foundation: a **relation** is a set of **tuples**; each tuple assigns values to **attributes**; each attribute takes values from a **domain**. These four concepts help us describe data structures independently of physical storage.

This article explains those concepts, distinguishes a schema from concrete data, connects the relational model with SQL, Java Stream, logic programming, and constraints, and shows how to verify data correctness.

## 1. The Big Picture of the Relational Model

Suppose a sales system needs to store customer information. We can describe a relation named Customer with three attributes:

| customer_id | full_name | email |
|---:|---|---|
| 101 | Nguyễn An | an@example.test |
| 102 | Trần Bình | binh@example.test |
| 103 | Lê Chi | chi@example.test |

We can read this table across four layers:

- **Relation Customer:** the customer dataset under consideration.
- **Tuple:** each row describes one customer—for example, the tuple with `customer_id` 101.
- **Attribute:** `customer_id`, `full_name`, and `email` are the named components in each tuple.
- **Domain:** `customer_id` has the positive integer domain; `full_name` has the valid name string domain; `email` has the domain of email addresses accepted by the system.

~~~mermaid
flowchart TD
    R["Relation Customer"] --> T1["Tuple for customer 101"]
    R --> T2["Tuple for customer 102"]
    R --> T3["Tuple for customer 103"]
    T1 --> A1["Attribute customer_id"]
    T1 --> A2["Attribute full_name"]
    T1 --> A3["Attribute email"]
    A1 --> D1["Positive integer domain"]
    A2 --> D2["Name string domain"]
    A3 --> D3["Valid email address domain"]
~~~

This is the logical view. When stored in a database, data may reside in disk pages, indexes, files, or caches. Those details do not change the logical meaning of the relation.

## 2. Relation

In the relational model, a relation is a set of tuples sharing the same attribute structure. The relation name identifies its business meaning—for example, Customer, Order, or Product.

### 2.1. Relation Schema and Relation Instance

Two concepts must be distinguished:

- **Relation schema:** describes the structure, consisting of the relation name and its attributes together with their corresponding domains.
- **Relation instance:** the set of tuples currently existing at a given point in time.

For example:

~~~text
Customer(customer_id: PositiveInteger,
         full_name: PersonName,
         email: EmailAddress)
~~~

This is the schema. The three customer tuples in the table above form a concrete instance of that schema. Tomorrow, tuples may be added to or deleted from the customer set, while the schema may remain unchanged.

A schema typically changes more slowly than data. A schema change—such as adding a `phone_number` attribute—is a structural change that queries, mappings, and tests must understand.

### 2.2. Relations Have Set Semantics

In the classical relational model, a relation is a **set** of tuples:

- There are no duplicate tuples.
- The order of tuples has no meaning.
- The order in which attributes are listed within a tuple does not determine meaning; attributes are identified by name and their corresponding position in the schema.

This differs from a typical SQL result table. SQL usually uses bag (multiset) semantics, so a query can return multiple identical rows—for example, when a projection drops the key or when a JOIN produces multiple results with the same displayed values. `DISTINCT` removes duplicate rows from query results. SQL also does not guarantee row order without `ORDER BY`.

| Characteristic | Mathematical Relational Model | Typical SQL Query Result |
|---|---|---|
| Duplicate tuples | None | May exist |
| Row order | None | Not guaranteed without ORDER BY |
| Attributes | Defined by the schema | Represented as columns |
| Values | Belong to the specified domain | Follow SQL types, may include NULL |

Therefore, when translating ideas from relational theory to SQL, remember that an SQL table is close to a relation but not completely identical to a mathematical relation.

### 2.3. Degree and Cardinality

Two commonly used measures:

- **Degree:** the number of attributes in the relation schema.
- **Cardinality:** the number of tuples in the relation instance at the point in time under consideration.

With Customer having three attributes and currently three customers, the degree is 3 and the cardinality is 3. When a customer is added, cardinality increases; when a new attribute is added to the schema, degree increases.

Do not confuse a relation's cardinality with the cardinality estimate used by a query optimizer. In query optimization, a cardinality estimate is usually an estimate of the intermediate or output row count of an operator.

## 3. Tuple

A tuple is a unit of data in a relation. With the Customer schema above, a tuple can be understood as:

~~~text
{
  customer_id: 101,
  full_name: "Nguyễn An",
  email: "an@example.test"
}
~~~

A tuple assigns one value to each attribute of the schema. The value must belong to the corresponding domain. Hence, a tuple has a structure consistent with other tuples in the same relation.

### 3.1. A Tuple Is Not Merely a Numbered Row

In a table UI, we often read data by row and column position. In the relational model, a tuple is a mapping from attribute name to value. This prevents confusion when the display column order changes.

For example, the following two presentations carry the same information if the attribute names are preserved properly:

~~~text
(customer_id = 101, full_name = "Nguyễn An")
(full_name = "Nguyễn An", customer_id = 101)
~~~

Tuples have no row order within a relation. However, some interchange formats or programming languages represent records as structures with ordered fields. When converting, map by name and schema rather than assuming positions always correspond.

### 3.2. Tuple Equality and Duplicates

Two tuples are considered equal when they have the same structure and corresponding values are equal according to the domain's semantics. In a mathematical relation, two equal tuples cannot appear as two separate elements of the same set.

In SQL, two identical rows can coexist in a table if there is no key or deduplication constraint. This can alter `COUNT`, `SUM`, or `JOIN` results. If the business requires each customer to have only one record per `customer_id`, express that with `PRIMARY KEY` or `UNIQUE` instead of relying on an assumption that data naturally will not duplicate.

### 3.3. Missing Values and NULL

The classical relational model assumes each attribute in every tuple has a value belonging to its domain. SQL adds `NULL` to represent unknown, inapplicable, or missing information. `NULL` is not the same as an empty string, the number 0, or a regular value in the domain.

In SQL:

~~~sql
SELECT customer_id
FROM Customer
WHERE email IS NULL;
~~~

Do not write `email = NULL` to check for missing values, because comparisons with `NULL` follow three-valued logic and usually evaluate to `UNKNOWN`. A `WHERE` condition retains only rows where the expression evaluates to `TRUE`.

When designing data, determine which attributes are required, which may be missing, and what missingness means. A `NOT NULL` constraint is one way to express that an attribute must have a value in SQL.

## 4. Attribute

An attribute is a named component in a relation schema. It describes one aspect of the stored entity or event.

Example in Order:

| Attribute | Meaning |
|---|---|
| order_id | Order identifier |
| customer_id | Customer placing the order |
| created_at | Creation timestamp |
| total_amount | Total amount |
| status | Order status |

### 4.1. Attribute Names and Scope

Attribute names need to be clear and consistent. Within a relation schema, each attribute must be distinct so that a tuple determines the corresponding value unambiguously. Two different relations may have attributes with the same name, such as `Customer.customer_id` and `Order.customer_id`.

When combining two relations, identify which attribute comes from which relation. In SQL, aliases and qualified names prevent ambiguity:

~~~sql
SELECT c.customer_id, c.full_name, o.order_id
FROM Customer AS c
JOIN Orders AS o
  ON o.customer_id = c.customer_id;
~~~

### 4.2. Attributes Describe Data, Not Procedures

An attribute typically describes a value of an entity or event. For example, `total_amount` is the order's monetary total; it does not itself describe the steps to compute the sum. The rule for calculating `total_amount` may reside in business logic, expressions, triggers, or application code.

Distinguishing data structure from calculation rules helps identify what needs testing. If `total_amount` is derived from `quantity` and `unit_price`, test the formula and when it updates. If it is stored directly, test consistency between the stored value and its source components.

### 4.3. Keys and Tuple Identification

A relation generally needs an attribute or group of attributes that can uniquely identify each tuple:

- **Superkey:** a set of attributes that uniquely identifies each tuple.
- **Candidate key:** a minimal superkey from which no attribute can be removed while preserving uniqueness.
- **Primary key:** the candidate key chosen as the primary identifier.
- **Foreign key:** an attribute or group of attributes referencing a key of another relation.

For example, `customer_id` can be the primary key of `Customer`. `Order` has `order_id` as its primary key and `customer_id` as a foreign key referencing `Customer`. Keys do not merely aid lookup; they express invariants about identity and relationships between data.

## 5. Domain

A domain is the set of valid values that an attribute can take. A domain defines the meaning and boundaries of the data.

For example:

| Attribute | Illustrative Domain | Business Rule |
|---|---|---|
| customer_id | Positive integer | Must not duplicate within Customer |
| email | Email-formatted string | May be required to be unique |
| total_amount | Decimal number | Non-negative |
| status | One of PENDING, PAID, CANCELLED | Accepts only defined statuses |
| created_at | Valid timestamp | Follows system timezone and conventions |

### 5.1. Data Type and Domain Are Related but Different

A data type typically defines representation and basic operations, such as integer, decimal, date, or string. A domain can be understood more broadly: the type plus constraints and business meaning.

For example, integer is a general type. `PositiveInteger` is a subdomain consisting of integers greater than 0. `CustomerId` can be a business domain based on `PositiveInteger` with an added uniqueness requirement in the `Customer` relation.

A domain can be described by:

- The set of allowed values.
- The representation type or structure.
- Validity constraints such as range, format, or enumerated values.
- The semantics of the values within the business domain.

In system design, avoid using an overly broad type when the business has clear bounds. For instance, using an integer for order status allows many meaningless values into the data; an enumerated domain restricts statuses to valid ones.

### 5.2. Subdomains and Domain Constraints

An attribute may take values from a subdomain of a general type. For example, age might use an integer type while the business domain is 0 to 130. Item quantity can be a non-negative integer. Discount rate can be a decimal in the range 0 to 1.

In SQL, `CHECK` can express certain constraints:

~~~sql
CREATE TABLE Product (
    product_id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL CHECK (price >= 0),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('ACTIVE', 'DISCONTINUED'))
);
~~~

Some DBMSs support `CREATE DOMAIN` to name a domain with a reusable type and condition. Example in PostgreSQL syntax:

~~~sql
CREATE DOMAIN positive_amount AS NUMERIC(12, 2)
    CHECK (VALUE >= 0);
~~~

The domain can then be used across multiple attributes requiring the same rule. Domain support and syntax vary among DBMSs; column-level `CHECK` constraints are more common when portability is needed.

### 5.3. Domains and Input Validation

Domain constraints should be checked at the appropriate boundaries. The UI can validate early for quick user feedback; the application validates business semantics; the database enforces final integrity constraints to protect data against all write paths.

Do not rely solely on UI validation, because data can arrive from APIs, batch jobs, scripts, or other services. When multiple components write to the same data store, storage-layer constraints keep invariants consistent.

## 6. Combining Relations, Tuples, Attributes, and Domains into a Schema

A simple sales system might have the relations:

~~~text
Customer(
    customer_id: PositiveInteger,
    full_name: PersonName,
    email: EmailAddress
)

Orders(
    order_id: PositiveInteger,
    customer_id: PositiveInteger,
    total_amount: NonNegativeMoney,
    status: OrderStatus
)
~~~

Where:

- `Customer` and `Orders` are relation names.
- Each line represents an attribute (and each row of data is a tuple).
- `customer_id`, `full_name`, `email`, `order_id`, `total_amount`, and `status` are attributes.
- `PositiveInteger`, `PersonName`, `EmailAddress`, `NonNegativeMoney`, and `OrderStatus` are illustrative domains.
- `Orders.customer_id` references `Customer.customer_id`, establishing the relationship between orders and customers.

This model expresses the rules:

1. Each customer has a unique identifier.
2. Each order has a unique identifier.
3. Each order belongs to an existing customer.
4. Total amount is non-negative.
5. Order status belongs to the allowed set of values.

A corresponding SQL excerpt:

~~~sql
CREATE TABLE Customer (
    customer_id BIGINT PRIMARY KEY CHECK (customer_id > 0),
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(320) NOT NULL UNIQUE
);

CREATE TABLE Orders (
    order_id BIGINT PRIMARY KEY CHECK (order_id > 0),
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    FOREIGN KEY (customer_id) REFERENCES Customer(customer_id)
);
~~~

This SQL snippet illustrates how to express part of the domains and invariants in the database. Rules such as properly formatted emails, valid state transitions across an order's lifecycle, or how total amount is calculated may require additional validation and business logic.

## 7. Relations and Relational Operations

Once data is modeled as relations, results can be described using operations on relations. The fundamental operations include:

- **Selection:** retrieving tuples that satisfy a condition.
- **Projection:** retaining a subset of attributes.
- **Union:** combining tuples from two compatible relations.
- **Difference:** retrieving tuples in the first relation that are not in the second.
- **Cartesian product:** pairing every tuple of one relation with every tuple of the other.
- **Join:** combining tuples according to a relationship condition.

For example, the requirement to retrieve paid orders for customer 101 can be described as:

~~~sql
SELECT order_id, total_amount
FROM Orders
WHERE customer_id = 101
  AND status = 'PAID';
~~~

Selection narrows the set of tuples according to the condition; projection retains `order_id` and `total_amount`. The SQL statement is a concrete notation on a DBMS, while relational algebra provides the mathematical foundation for reasoning about transformations.

### 7.1. Joins and Relationships Between Tables

A join lets us combine information from multiple relations:

~~~sql
SELECT c.customer_id, c.full_name, o.order_id, o.total_amount
FROM Customer AS c
JOIN Orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

The result pairs each customer with their matching orders. A customer can appear multiple times if they have multiple paid orders. This is the correct outcome under the one-to-many relationship between `Customer` and `Orders`.

When reading a join, ask:

- Through which attributes are the two relations related?
- Do the join attributes have keys and foreign keys?
- How many tuples on the right can one tuple on the left match?
- What happens when there is no matching tuple?
- Should unmatched tuples be retained via an outer join?

These questions help detect joins on wrong keys, unexpected row multiplication, or lost data caused by inner joins.

## 8. Connections to Other Declarative Representations

The concepts of relation, tuple, attribute, and domain are not limited to SQL. They also help understand data as it moves across different technologies.

### 8.1. SQL

SQL represents relations as tables, tuples as rows, attributes as columns, and domains via types and constraints. A query describes the target result set. The query optimizer chooses an appropriate execution plan.

Remember that SQL uses bag semantics in many operations and has `NULL`. Therefore, you must deliberately use keys, `DISTINCT`, `NOT NULL`, `CHECK`, `ORDER BY`, and other constraints according to the requirements.

### 8.2. Java Stream

In Java, data is often represented as objects or records:

~~~java
record Customer(long customerId, String fullName, String email) {}
~~~

A `List<Customer>` can be processed with Stream:

~~~java
List<String> names = customers.stream()
    .filter(customer -> customer.customerId() > 0)
    .map(Customer::fullName)
    .toList();
~~~

Records provide attribute structure; Java types constrain part of the value domain; validation adds business conditions. Stream describes the element filtering and mapping pipeline.

However, `List` is an ordered sequence and can contain duplicates. It does not automatically possess the set semantics of a relation. If deduplication is desired, define the criteria explicitly using `equals`/`hashCode`, `distinct`, or an appropriate set. To enforce a unique key, express it via validation or a lookup structure.

### 8.3. Logic Programming

In Datalog, a relation can be represented by a predicate whose facts are the tuples of that relation:

~~~prolog
customer(101, "Nguyen An").
customer(102, "Tran Binh").
orders(5001, 101, 250000).
orders(5002, 101, 400000).
~~~

The `customer` predicate has two arguments; each fact is a tuple. The predicate name and argument positions determine the meaning of each attribute. A system may apply type conventions or data checks to ensure arguments belong to appropriate domains.

Rules can combine relations:

~~~prolog
customer_with_paid_order(CustomerId) :-
    orders(OrderId, CustomerId, Amount),
    paid(OrderId),
    Amount > 0.
~~~

Here the engine finds bindings satisfying the rule's conditions. This can be seen as a way of describing an output relation from input relations.

### 8.4. Constraint Programming

In constraint programming, a domain becomes the value domain of a variable. For example, the variable `assigned_employee` may take one of the eligible employees. Constraints define which combinations of values are permitted.

~~~text
assigned_employee[shift_1] in {employee_1, employee_2, employee_3}
assigned_employee[shift_2] in {employee_1, employee_2, employee_3}
assigned_employee[shift_1] != assigned_employee[shift_2]
~~~

Value domains bound the search space; constraints eliminate invalid combinations. The solver finds an assignment satisfying all conditions or reports that no solution exists.

### 8.5. DSLs and Desired State

A DSL can name domains and express conditions on attributes using syntax close to the business language. For instance, the rule "`total_amount` must be non-negative" can be declared in a schema or DSL validation. The DSL engine interprets rules according to defined semantics.

Desired-state configuration is also structured data: field names correspond to attributes, each configuration is a value structure, and the schema defines valid domains. A controller inspects configurations, compares actual state, and takes action to reach the desired state. Here, declarative data describes resources and state rather than just table rows.

## 9. Checking Data Model Quality

A good schema accurately models the business domain and protects critical invariants. You can use the following checklist when designing a relation:

| Item | Verification Question | Common Expression |
|---|---|---|
| Identity | What uniquely identifies a tuple? | PRIMARY KEY, candidate key |
| Domain | Which values are allowed? | Type, domain, CHECK, enum |
| Required | Can the attribute be missing? | NOT NULL, validation |
| Uniqueness | On which attributes may two tuples share values? | UNIQUE, key |
| Reference | Which data can a tuple link to? | FOREIGN KEY |
| Multiplicity | How many other tuples can one tuple link to? | Cardinality, business constraint |
| Time | At what point in time is the value evaluated? | Timestamp, transaction, version |
| Duplicates | Should results remove duplicate tuples? | DISTINCT, set, key |
| Order | Does order have business meaning? | ORDER BY or explicit order attribute |

Some common mistakes:

- Using free-form strings for statuses, allowing misspelled values into the data.
- Using binary floating-point numbers for money, causing unwanted rounding errors; usually an appropriate decimal type should be chosen.
- Omitting keys, leading to duplicate records and joins multiplying results.
- Omitting foreign keys, allowing data to reference non-existent customers.
- Confusing `NULL` with an empty string or default value.
- Relying on SQL row order even without `ORDER BY`.
- Mapping data by column position instead of field name, causing bugs when the schema changes.

## 10. Self-Check Exercises

### Exercise 1: Identifying the Four Concepts

Given the data:

| product_id | name | price | status |
|---:|---|---:|---|
| 1 | Keyboard | 500000 | ACTIVE |
| 2 | Mouse | 200000 | ACTIVE |

Identify:

1. What is the relation name?
2. What values make up a tuple in this data?
3. What are the attributes?
4. What are reasonable domains for `price` and `status`?
5. What constraints ensure `product_id` is unique and `price` is non-negative?

### Exercise 2: Distinguishing Schema and Instance

If a new product is added, what changes: the schema or the relation instance? If a `description` attribute is added to Product, what changes? Explain with two separate examples.

### Exercise 3: Distinguishing Relation and SQL Result

Write a query to retrieve customer emails from `Orders` joined with `Customer`. If a customer has multiple paid orders, can the result repeat emails? When is using `DISTINCT` business-correct?

### Exercise 4: Mapping to Java and Logic

Create a `Product` record in Java with `productId`, `name`, `price`, and `status`. Write validation for a non-negative `price` domain and `status` belonging to a valid set of values. Then represent the two products as facts in a logic predicate.

### Exercise 5: Modeling Domains and Constraints

Design the relation `Enrollment(student_id, course_id, enrolled_at)`. Determine the domain of each attribute, the primary key or candidate keys, foreign keys, and the condition preventing a student from enrolling twice in the same course.

## 11. Things to Remember When Reading a Data Model

When encountering a table, record, predicate, or configuration, ask in order:

1. Is the data unit being described a relation, event, object, or resource?
2. What attributes does a tuple or record have?
3. From which domain does each attribute take its values?
4. What uniquely identifies a data unit?
5. Through which keys or rules do units relate to one another?
6. Can data be missing, duplicated, or require ordering?
7. Which engine checks and enforces those conditions?

Once you can answer these questions, you can translate business requirements into clear data structures and declarative rules. This is the foundation for writing correct queries, building safe pipelines, modeling facts and constraints, and testing engine behavior on real data.
