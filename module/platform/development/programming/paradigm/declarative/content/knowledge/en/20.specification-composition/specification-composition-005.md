# Name Scopes, Aliases, and Avoiding Conflicts During Composition

## 1. Why Does Specification Composition Require Name Management?

Declarative programming allows describing conditions, queries, rules, schemas, or desired states. A specification can be written separately and then combined with other specifications to form a larger requirement.

For example, an order search system might combine conditions:

- The order belongs to the current customer.
- The order has not been cancelled.
- The order was created within the requested time range.
- The order total exceeds a threshold.

When each condition is defined in different modules, they may use the same names such as `status`, `id`, `owner`, or `createdAt`. Without rules for scope and resolution, the engine may not know which field, variable, or specification a name refers to.

The same issue arises when composing SQL queries, JSON Schemas, DSLs, logic rules, Java Specifications, or configuration layers. A name is how we refer to an entity; a scope defines where a name has meaning; a namespace defines an identifier space; an alias provides an alternative name with a defined scope of use.

A good design must clarify:

- Where is each name declared?
- Which names are visible at the current location?
- If multiple declarations with the same name appear, which rule selects one?
- Does an alias preserve the identity of the original entity?
- When composing specifications, does the engine report an error, require qualification, or automatically pick a declaration?
- If names do not collide yet conditions contradict each other, how is that detected?

## 2. Distinguishing Identifier, Binding, Scope, Namespace, and Alias

These concepts are related but not synonymous:

| Concept | Meaning | Example |
| --- | --- | --- |
| Identifier | Name string used for reference | `customerId` |
| Declaration | Place where a name is created and associated with an entity | declaring variable `customerId` |
| Binding | Relationship between an identifier and the referenced entity | `customerId` points to the current variable |
| Scope | Region where a binding is in effect | method block, query block |
| Namespace | Identifier space used to distinguish names | `sales.Order`, `billing.Order` |
| Qualified name | Name accompanied by a path or namespace | `billing.Order` |
| Alias | Alternative name for an existing entity | `orders AS o` |
| Shadowing | Inner declaration hiding a name in an outer scope | local variable with the same name as a field |

An identifier is merely how a name is written. Its meaning comes from its binding in the current scope. The same string `customerId` can refer to different variables in two methods or two query blocks.

An alias does not create a new business entity. It creates another way to refer to one within a certain scope. If an alias is treated as an independent copy, the system may lose provenance information or permit inconsistent configurations.

## 3. Scope Determines Where a Name Is Valid

Scopes can be organized across multiple levels:

~~~text
Application
  |
  +-- Module / Package
  |      |
  |      +-- Type / Schema
  |             |
  |             +-- Method / Query block
  |                    |
  |                    +-- Local variable / Alias
  |
  +-- Plugin namespace
~~~

A name may be valid in one scope yet invisible in another. For example:

- Local variables exist only within a block.
- Fields are accessed through an instance or type.
- Table aliases are valid only inside a query block.
- JSON Schema definitions are referenced via URI and JSON Pointer.
- Variables in a rule may apply only within one rule or one quantifier.
- Configuration names may be inherited from a parent module or overridden in a child environment.

Do not use a single global name table for all components if the language or system already has natural scopes. Explicitly specify how lookup proceeds from the current scope to parent scopes, imported namespaces, and global registries.

## 4. Lexical Scope and Dynamic Scope

In lexical scope, bindings are determined by the textual structure of the program or specification. Readers can inspect declaration locations and nested structure to know what a name refers to.

Invalid example in Java: declaring a local variable with the same name in a nested block of the same method.

~~~java
String status = "OPEN";

if (ready) {
    String status = "READY";
    process(status);
}
~~~

In Java, redeclaring a local variable `status` in a nested block within the same method as above is invalid because local variable declaration scope does not permit redeclaration that way. A valid shadowing example is a field shadowed by a local variable or parameter:

~~~java
class OrderView {
    private String status = "UNKNOWN";

    void render(String status) {
        System.out.println(status);       // parameter
        System.out.println(this.status);  // field
    }
}
~~~

In many languages, dynamic scope resolves names based on the runtime call stack. This makes results depend on the caller and is harder to analyze. Declarative DSLs should prefer lexical rules or static, explainable resolution rules.

## 5. Namespaces Distinguish Identical Names

Two modules may both define `Order`:

~~~text
sales.Order
billing.Order
~~~

The short name `Order` can be ambiguous if both namespaces are imported. Qualified names preserve origin information:

~~~java
sales.Order salesOrder;
billing.Order billingOrder;
~~~

In real Java, fully qualified package names can be used directly in source code when distinguishing two types with the same simple name. Java does not have import alias syntax for types like some other languages.

Namespaces should be stable, have clear owners, and avoid depending on mutable display names. For plugins or extension modules, grant dedicated namespaces instead of requiring all plugins to share a global short-name registry.

## 6. Qualified Names and Lookup Rules

A system can define a resolution order such as:

1. Look up local names in the current scope.
2. Look up names in parent scopes following lexical rules.
3. Look up explicitly imported names.
4. Look up names in configured default namespaces.
5. If still not found, report an unresolved identifier.
6. If multiple bindings have the same priority, report an ambiguous identifier.

Example:

~~~text
current scope: orderQuery
local alias: customer -> crm.Customer
imported type: billing.Money

customer.status  -> crm.Customer.status
Money            -> billing.Money
sales.Order      -> sales.Order
~~~

Do not silently pick the first binding in a list when two candidates have equal priority. File order or plugin load order is not a stable resolution rule.

## 7. An Alias Is a Scoped Alternative Name

Aliases shorten expressions or distinguish roles of a data source:

~~~sql
SELECT o.id, c.name
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id;
~~~

In this query:

- `orders` is the table name.
- `o` is the alias for table `orders`.
- `customers` is the table name.
- `c` is the alias for table `customers`.

Aliases make expressions shorter and clarify which source a column comes from. They do not alter the identity of the underlying table or data.

Aliases are useful when:

- Source names are long.
- Joining multiple tables that share column names.
- One source serves multiple roles in the same query.
- Stable output names are needed for a projection.
- Separating internal names from public API or report names.

## 8. Alias Naming Guidelines

A good alias should:

- Reflect the role meaningfully, not just a single letter in complex queries.
- Be stable within the scope of the specification.
- Not collide with another alias in the same scope.
- Not shadow important names if the language allows shadowing.
- Not mislead readers into confusing an alias with the entity name.
- Be declared close to where it is used.

Example:

~~~sql
SELECT
    paid_order.id,
    buyer.display_name
FROM orders AS paid_order
JOIN customers AS buyer
    ON buyer.id = paid_order.customer_id;
~~~

The aliases `paid_order` and `buyer` are longer than `o` and `c`, yet they can be much easier to understand when a query has multiple joins and subqueries.

In short queries, aliases `o` and `c` remain reasonable if conventions are consistent. There is no single optimal alias length for every situation.

## 9. Aliases Should Not Hide Semantics

An alias like `x`, `tmp`, or `data` shortens expressions without conveying role. In a DSL, alias names can be part of a readable contract:

~~~text
let activeCustomers = customers where status == ACTIVE
let overdueInvoices = invoices where dueDate < today

activeCustomers join overdueInvoices
    on activeCustomers.id == overdueInvoices.customerId
~~~

Renaming the alias `activeCustomers` to `x` may remain structurally valid yet obscure intent. Aliases should help readers recognize roles and sources.

Do not use an alias to make two incompatible types look alike. For example, aliasing `Money` as `Length` does not create a valid conversion.

## 10. Shadowing and Risks When Composing Specifications

Shadowing occurs when a name in an inner scope hides a name in an outer scope:

~~~text
outer scope:
  status = ORDER_STATUS

inner scope:
  status = PAYMENT_STATUS
~~~

In the inner scope, references to `status` may resolve to `PAYMENT_STATUS`. If the author assumed it still meant `ORDER_STATUS`, the rule applies incorrectly.

Shadowing is occasionally handy for reusing local names, but in multi-layered declarative DSLs it can cause confusion. Decide:

- Is shadowing allowed?
- Must redeclaration be explicit?
- Should warnings be emitted when a name is shadowed?
- Can qualified names access the outer binding?
- Does shadowing apply identically to aliases, rule variables, and schema names?

For policies and rules affecting critical data, restricting shadowing usually makes reviews safer.

## 11. Name Conflicts Differ from Logical Contradictions

Two issues must be distinguished:

**Name conflict:** two declarations share the same name in the same scope, or resolution cannot determine a unique binding.

**Semantic conflict:** specifications have distinct names yet cannot be satisfied simultaneously.

Example of a name conflict:

~~~text
rule A declares: status
rule B declares: status
composition scope: global
result: ambiguous binding
~~~

Example of a logical contradiction:

~~~text
specification A: age >= 18
specification B: age < 18
combined with AND
result: unsatisfiable
~~~

Renaming `age` to `customerAge` does not resolve a logical contradiction. Conversely, two conditions may be logically compatible yet still fail to compose if the engine cannot distinguish two bindings with the same name.

Compilers or engines should report these two error categories separately along with the source locations and origins of each specification.

## 12. Types of Conflicts During Composition

| Conflict Type | Example | Handling |
| --- | --- | --- |
| Identifier collision | Two fields with the same name in one namespace | Qualification or rename |
| Alias collision | Two tables sharing alias `o` in one query block | Assign distinct aliases |
| Binding ambiguity | Name imported from two namespaces | Explicit import or qualified name |
| Shadowing | Local name hides outer scope name | Restrict shadowing or qualify |
| Type conflict | One name expected to be both `Money` and `Length` | Use distinct semantic types |
| Schema conflict | Two schemas declare differently for the same identifier | Namespace/version or rule-based merge |
| Precedence conflict | Two configs set the same key | Explicit override policy |
| Logical conflict | AND conditions cannot hold simultaneously | Satisfiability analysis |
| Version conflict | Two modules require incompatible contract versions | Version pinning or adapter |

Do not try to solve every kind of conflict by renaming. First determine whether the conflict lies in identity, type, precedence, or logic.

## 13. Alpha-Renaming: Renaming Variables Without Changing Meaning

In logic and lambda calculus, alpha-renaming is renaming a bound variable within its scope while preserving the expression's meaning.

Example:

\[
\forall x,\; P(x)
\]

and:

\[
\forall y,\; P(y)
\]

have the same meaning provided the rename applies only to the bound variable and all its corresponding occurrences.

When composing two expressions:

\[
(\forall x,\; P(x)) \land (\forall x,\; Q(x))
\]

the two `x` variables belong to two separate quantifier scopes. A composer can rename one variable to `y` to avoid capture or clarify structure:

\[
(\forall x,\; P(x)) \land (\forall y,\; Q(y))
\]

Renaming must update every reference belonging to that binding consistently. Naive string replacement can accidentally rename field names or unrelated identifiers.

## 14. Variable Capture During Substitution

A subtle bug in expression substitution is variable capture: a free variable accidentally becomes bound after inserting an expression into another scope.

Example:

\[
\lambda x.\; \lambda y.\; x
\]

If you naively substitute `x` with `y`, you get:

\[
\lambda x.\; \lambda y.\; y
\]

However, `y` in the substituted expression may have been a free variable; after insertion, it gets captured by the inner lambda `y`. The result changes meaning.

Capture-avoiding substitution must alpha-rename conflicting bound variables before insertion. DSLs or rule engines supporting macros, templates, or substitution must handle bindings structurally rather than via pure string replacement.

## 15. Composing Specifications with AND, OR, and NOT

A `Specification` typically describes the set of objects satisfying a condition. Specifications can be combined:

- AND: the object must satisfy both.
- OR: the object satisfies at least one.
- NOT: the object does not satisfy the condition.

If A and B are sets of objects:

\[
A \land B = A \cap B
\]

\[
A \lor B = A \cup B
\]

\[
\neg A = U \setminus A
\]

Here `U` is the universe or domain of objects under consideration. NOT requires a well-defined domain; without knowing `U`, the complement may be unclear.

Example:

~~~text
EligibleCustomer =
    AdultCustomer AND VerifiedCustomer

SearchableOrder =
    (OpenOrder OR PaidOrder) AND RecentOrder
~~~

Composition operators should have clear semantics and preserve the type of the object being checked.

## 16. Operator Precedence and Grouping

The expression:

~~~text
A OR B AND C
~~~

may be read as `A OR (B AND C)` if AND has higher precedence than OR. However, if a DSL does not publish precedence rules, users might read it as `(A OR B) AND C`.

A specification language should:

- Formally define precedence and associativity.
- Support parentheses.
- Display the AST or normalized expression when debugging.
- Not rely on line order or import order to determine grouping.

Write explicitly:

~~~text
A OR (B AND C)
~~~

or:

~~~text
(A OR B) AND C
~~~

For policies affecting access control or payments, test grouping with cases that distinguish the two interpretations.

## 17. Algebraic Properties and Optimization Limits

For pure predicates, AND and OR usually satisfy:

- Commutativity: `A AND B` is equivalent to `B AND A`.
- Associativity: `(A AND B) AND C` is equivalent to `A AND (B AND C)`.
- Idempotence: `A AND A` is equivalent to `A`.
- Distributivity: `A AND (B OR C)` is equivalent to `(A AND B) OR (A AND C)`.

These transformations allow engines to optimize expressions.

However, if a specification has side effects, time dependence, network access, or business-significant logging, reordering can alter behavior. For example, predicate A sends a request and predicate B checks a cache; swapping order is no longer harmless.

Therefore, engines should apply algebraic optimizations only when semantics guarantee expressions are pure or when the contract permits reordering evaluation.

## 18. Conflict Resolution Policies Must Be Explicit

When two specifications declare the same attribute or alias, the system needs a policy:

- **Reject:** refuse composition when a conflict occurs.
- **Require qualification:** require the user to specify a namespace.
- **Rename:** generate a new name for one binding.
- **Merge:** combine according to a defined rule.
- **Override:** a higher-priority source replaces the lower-priority source's value.

No single choice fits every kind of data. For schema types or security policies, rejecting is usually safer than silent override. For environment configuration, override may be intentional if priority order is documented.

Do not use last-write-wins as a universal default. Results can depend on file load order or plugin load order and become hard to reproduce.

## 19. Imports and Aliases in Java

Java allows importing types or static members to shorten names:

~~~java
import java.util.List;
import java.time.Instant;
import static java.util.Comparator.comparing;
~~~

Java does not support import alias syntax like:

~~~text
import java.sql.Date as SqlDate
~~~

To distinguish two types with the same simple name, reference one by its fully qualified name where needed:

~~~java
java.sql.Date sqlDate;
java.util.Date utilDate;
~~~

Or use a wrapper/domain type whose name expresses business meaning. Avoid renaming classes within a package merely to dodge an import conflict when the domain name has stable meaning.

When two static imports introduce the same method or field name into scope, calls can become ambiguous. Qualifying through the declaring class or removing conflicting static imports makes provenance clearer.

## 20. Import Aliases in Supporting Languages

Some languages support import aliases. For example, Kotlin:

~~~kotlin
import java.sql.Date as SqlDate
import java.util.Date as UtilDate

val createdAt: UtilDate = UtilDate()
val businessDate: SqlDate = SqlDate.valueOf("2026-01-31")
~~~

The alias here distinguishes two types both named `Date`. It does not alter the actual class or type semantics.

When porting code between languages, do not assume every language shares the same aliasing features. In Java, qualified names or wrapper types are the corresponding mechanism.

## 21. SQL: Table Aliases and Column Qualification

In a query with multiple tables containing an `id` column:

~~~sql
SELECT id, status
FROM orders AS o
JOIN payments AS p ON p.order_id = o.id;
~~~

`id` is ambiguous if both sources have columns with that name. Qualify them:

~~~sql
SELECT
    o.id AS order_id,
    p.id AS payment_id,
    o.status AS order_status,
    p.status AS payment_status
FROM orders AS o
JOIN payments AS p ON p.order_id = o.id;
~~~

Qualification determines which source a column belongs to. Output aliases `order_id` and `payment_id` clearly name the returned projection.

In complex queries, use consistent aliases and avoid reusing the same alias for two sources within the same query block.

## 22. Scope of Aliases in SQL

Table aliases are typically valid within the query block where they are declared. An alias inside a subquery does not automatically become visible in the outer query:

~~~sql
SELECT recent.order_id
FROM (
    SELECT o.id AS order_id
    FROM orders AS o
    WHERE o.created_at >= DATE '2026-01-01'
) AS recent;
~~~

In the outer query, the source name is `recent`; alias `o` belongs to the inner query block.

`SELECT` expression aliases have their own visibility rules. In many DBMSs, an output alias can be used in `ORDER BY` but not in `WHERE` of the same query block due to logical query processing order. Some dialects differ. When portability is needed, repeat the expression or use a derived table/CTE to establish a clear scope.

Do not infer SQL alias scope solely from textual position without considering query blocks and dialect rules.

## 23. CTEs and Temporary Relation Names

A Common Table Expression names a subquery within the scope of one statement:

~~~sql
WITH recent_orders AS (
    SELECT id, customer_id, created_at
    FROM orders
    WHERE created_at >= DATE '2026-01-01'
),
active_customers AS (
    SELECT id, display_name
    FROM customers
    WHERE active = TRUE
)
SELECT
    ro.id AS order_id,
    ac.display_name AS customer_name
FROM recent_orders AS ro
JOIN active_customers AS ac ON ac.id = ro.customer_id;
~~~

The names `recent_orders` and `active_customers` break the query into independently readable specifications. Aliases `ro` and `ac` are local names of those relations in the final query.

CTE names should avoid colliding with other CTEs in the same `WITH` scope. When using recursive or nested CTEs, follow the dialect's resolution rules.

## 24. JSON Schema: Namespaces and Definition Reuse

JSON Schema supports identifying schemas via `$id` and reusing definitions via `$ref`. A schema can store definitions inside `$defs`:

~~~json
{
  "$id": "https://schemas.example.test/order/v1",
  "$defs": {
    "Money": {
      "type": "object",
      "properties": {
        "amount": {"type": "number"},
        "currency": {"type": "string"}
      },
      "required": ["amount", "currency"]
    }
  },
  "type": "object",
  "properties": {
    "total": {"$ref": "#/$defs/Money"}
  }
}
~~~

Here `$id` establishes a URI identifier for the schema; `$defs.Money` names a local definition; `$ref` points to that definition via a JSON Pointer fragment.

Two different schemas can both define `$defs.Money` without conflict if they have different base URIs. When merging schemas, preserve or update `$id` and rewrite all corresponding references.

## 25. allOf, anyOf, oneOf, and not

JSON Schema provides composition keywords:

| Keyword | Meaning |
| --- | --- |
| `allOf` | Instance must be valid against all subschemas |
| `anyOf` | Instance must be valid against at least one subschema |
| `oneOf` | Instance must be valid against exactly one subschema |
| `not` | Instance must not be valid against the subschema |

Example:

~~~json
{
  "allOf": [
    {"$ref": "#/$defs/BaseOrder"},
    {
      "properties": {
        "status": {"const": "OPEN"}
      },
      "required": ["status"]
    }
  ]
}
~~~

`allOf` is an intersection of constraints, not class inheritance. If one subschema requires `status` to be `OPEN` and another requires `status` to be `CLOSED`, no instance can satisfy both.

`oneOf` requires particular attention: if an instance satisfies two subschemas simultaneously, it is invalid because exactly one branch is required.

## 26. Conflicts When Composing JSON Schemas

Two schemas can declare the same property name with conflicting constraints:

~~~json
{
  "allOf": [
    {
      "properties": {
        "age": {"type": "integer", "minimum": 18}
      },
      "required": ["age"]
    },
    {
      "properties": {
        "age": {"type": "integer", "maximum": 17}
      },
      "required": ["age"]
    }
  ]
}
~~~

The name `age` does not collide in identity because both subschemas constrain the same property. Because both subschemas require `age`, the valid domain is empty: `age` must simultaneously be greater than or equal to 18 and less than or equal to 17.

This is a semantic conflict, not a name collision. Renaming one property to `customerAge` would alter data meaning and is not an equivalent fix.

## 27. additionalProperties and Composition

A common mistake when composing object schemas is putting `additionalProperties: false` in one subschema and expecting properties declared in another subschema to still be accepted.

In JSON Schema, `additionalProperties` is evaluated relative to properties declared within the same schema object per that keyword's semantics. Thus, in some `allOf` structures, properties declared in another branch can still be treated as additional.

For example, a closed base schema can reject a new field added in an extension branch. In modern dialects supporting `unevaluatedProperties`, that keyword can inspect properties not yet evaluated after composition. Verify the specific dialect/version before using it.

Do not treat `allOf` as textual merging of two object schemas. Test validation outcomes with representative instances, especially with `additionalProperties`, `unevaluatedProperties`, and `required`.

## 28. DSLs: Symbol Tables and Name Resolution

A DSL typically needs a compiler or interpreter to build a symbol table mapping names to bindings:

~~~text
source text
   |
   v
lexer / parser
   |
   v
AST
   |
   v
scope analysis
   |
   v
symbol table
   |
   v
name resolution
   |
   v
type checking / validation
   |
   v
execution plan
~~~

A symbol table can store:

- Declared name.
- Symbol kind: variable, function, rule, schema, alias.
- Containing scope.
- Symbol type or schema.
- Source location for error reporting.
- Owning namespace and module.
- Resolved binding.

When the parser encounters an identifier, the compiler should not merely look up the string in a global map. It must account for scopes, namespace imports, and shadowing rules.

## 29. DSL Example with Namespaces and Aliases

~~~text
namespace sales

specification OpenOrder =
    order.status == "OPEN"

specification RecentOrder =
    order.createdAt >= request.since

alias Buyer = crm.Customer

query SearchOrders {
    from sales.Order as order
    join Buyer as buyer
        on buyer.id == order.customerId
    where OpenOrder and RecentOrder
}
~~~

This example illustrates a hypothetical DSL. The DSL's rules must define:

- Do `OpenOrder` and `RecentOrder` belong to namespace `sales` or query scope?
- Is `order` declared by `from` and valid only inside the query?
- Is `Buyer` a type alias or a relation alias?
- Against which schema is `buyer.id` resolved?
- Is `request.since` an input variable or an object field?

If these distinctions are not clear, a name can accidentally resolve to the wrong binding.

## 30. Variable Scope in Logic Rules

In logic programming, variables are usually bound within a single rule or query. Example:

~~~prolog
eligible_customer(Customer) :-
    verified(Customer),
    \+ blocked(Customer).
~~~

`Customer` is a rule variable. When combining multiple rules, each rule has its own variable scope according to language semantics. The engine must avoid treating two variables with the same name in two rules as one global variable.

Example:

~~~prolog
can_ship(Order) :-
    order_customer(Order, Customer),
    eligible_customer(Customer).

eligible_customer(Person) :-
    verified(Person),
    \+ blocked(Person).
~~~

`Customer` and `Person` are local variables in two rules; the relationship between them is established by the argument passed to `eligible_customer`. Renaming a variable inside one rule does not change logic if all occurrences are updated consistently.

## 31. Composable Specifications in Java

A `Specification` can represent a composable predicate:

~~~java
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);

    default Specification<T> and(Specification<T> other) {
        return candidate ->
            this.isSatisfiedBy(candidate)
                && other.isSatisfiedBy(candidate);
    }

    default Specification<T> or(Specification<T> other) {
        return candidate ->
            this.isSatisfiedBy(candidate)
                || other.isSatisfiedBy(candidate);
    }

    default Specification<T> not() {
        return candidate -> !this.isSatisfiedBy(candidate);
    }
}
~~~

Specifications:

~~~java
Specification<Order> open =
    order -> order.status() == OrderStatus.OPEN;

Specification<Order> highValue =
    order -> order.total().compareTo(Money.of("1000", "USD")) > 0;

Specification<Order> recent =
    order -> !order.createdAt().isBefore(cutoff);

Specification<Order> searchable = open.and(highValue).and(recent);
~~~

Because all share `Specification<Order>`, the compiler prevents directly combining `Specification<Customer>` with `Specification<Order>`. Generic types protect object kind, while field meanings and currency units still need domain modeling.

In real systems, a `Specification` can be translated into a SQL predicate, Criteria API, or query plan. Composition must then preserve consistent semantics between in-memory evaluation and database translation.

## 32. Specification Names and Variable Names in Registries

If a system stores specifications by name for reuse, the registry needs namespaces:

~~~text
sales.OpenOrder
sales.RecentOrder
billing.PastDueInvoice
identity.VerifiedCustomer
~~~

Do not store everything under short keys like `OpenOrder`, `RecentOrder`, `PastDueInvoice` in a global map if multiple modules can define colliding names.

A registry can support aliases:

~~~text
alias CurrentOpenOrders = sales.OpenOrder AND sales.RecentOrder
~~~

The alias `CurrentOpenOrders` should point to a resolved AST or specification identity, rather than storing a string to concatenate arbitrarily everywhere.

If the original specification changes, decide whether the alias follows a dynamic reference or a snapshot version. That decision affects reproducibility and auditing.

## 33. Configuration Overlays and Precedence

Configuration composition often uses multiple layers:

~~~text
defaults
   |
   v
module config
   |
   v
environment config
   |
   v
deployment override
   |
   v
effective configuration
~~~

Example:

~~~yaml
defaults:
  timeoutSeconds: 10
  retries: 2

staging:
  timeoutSeconds: 20

deployment:
  retries: 4
~~~

The effective result can be `timeoutSeconds = 20` and `retries = 4` if priority order is defined as in the diagram.

However, configuration must clarify:

- Deep merge or replace whole objects?
- Are lists appended, replaced, or merged by key?
- Does `null` mean delete, reset, or an explicit value?
- Are unknown keys ignored or rejected?
- Can two layers setting the same key override each other?
- Which sources are allowed to override security-sensitive settings?

Do not rely on the accidental order in which files are read. Define precedence and record the provenance of final values so effective configuration can be explained.

## 34. Namespaces for Plugins and Extensions

In systems allowing plugins to declare rules or schemas, each plugin should have its own namespace:

~~~text
plugin.shipping.DistanceLimit
plugin.billing.CreditPolicy
plugin.identity.VerificationRule
~~~

Benefits:

- Avoids short-name collisions.
- Enables restricting registration rights by namespace.
- Makes tracing rule origins easier.
- Allows versioning or disabling a plugin independently.
- Reduces dependence on load order.

Do not allow a plugin to override another module's rule merely by sharing its name. If an extension needs to replace behavior, there must be a published extension point, clear ownership, and controlled override policy.

## 35. Aliases Can Stabilize External Contracts

Aliases are sometimes used to keep a public name stable while the implementation changes:

~~~text
public specification: EligibleBuyer
internal implementation:
    crm.CustomerVerified AND risk.ScoreAccepted
~~~

Consumers depend on `EligibleBuyer`. The module owning the alias can swap the implementation without forcing every consumer to know internal names.

To keep aliases from becoming a deceptive wrapper:

- Document the owner and version.
- Clarify whether the alias is public API.
- Maintain tests guaranteeing semantics.
- Record dependencies on underlying specifications.
- Have deprecation rules when changing or removing it.
- Never silently change an alias's meaning.

A stable public name does not mean the implementation can change arbitrarily without affecting consumers.

## 36. Diagnosing Name Resolution Errors

Good error messages should report:

- The offending identifier.
- The current scope.
- Candidates found.
- Each candidate's namespace.
- Declaration locations.
- Suggested qualification or alias.

Example:

~~~text
AMBIGUOUS_IDENTIFIER: Order

Candidates:
  sales.Order
    declared at sales/order.dsl:12
  billing.Order
    declared at billing/order.dsl:8

Use a qualified name or declare an explicit alias.
~~~

For a duplicate alias:

~~~text
DUPLICATE_ALIAS: customer

First declaration: query.dsl:4
Second declaration: query.dsl:9

Aliases must be unique within query scope.
~~~

For a semantic conflict, report the involved constraints:

~~~text
UNSATISFIABLE_SPECIFICATION:
  age >= 18  from adult-policy.dsl:3
  age < 18   from minor-policy.dsl:7
~~~

Source-attributed diagnostics help users fix specifications without guessing how the engine resolved names.

## 37. Testing Scope and Aliases

Test cases should cover:

1. Local names resolve before outer-scope names per published rules.
2. Qualified names always point to the expected namespace.
3. Identical names in two namespaces do not collide.
4. Duplicate aliases in the same scope are rejected.
5. Aliases in a nested query block do not leak to the outer query.
6. Shadowing is permitted or rejected per policy.
7. Alpha-renaming does not alter expression results.
8. Substitution does not cause variable capture.
9. Import ambiguity is reported rather than picked arbitrarily.
10. `allOf`/`anyOf`/`oneOf`/`not` have exact semantics.
11. SQL projection aliases are used within dialect scope rules.
12. Configuration overlays have deterministic precedence.
13. Semantic conflicts are distinguished from name conflicts.
14. Error messages include source locations and candidates.

For compilers or DSL engines, test the resolved AST in addition to final execution results. That catches misbound names even when sample data happens to produce the same output.

## 38. Property-Based Testing for Renaming

If alpha-renaming is implemented properly, renaming a bound variable to a fresh non-colliding name must not change semantics.

One property:

~~~text
evaluate(expression)
==
evaluate(alphaRename(expression, freshName))
~~~

Generators should produce expressions with nested scopes, shadowing, and free variables. Tests must verify that bound references are updated while free variables retain their original bindings.

Similarly, replacing a SQL alias with a fresh unique alias within the same query block should not change query results if all references are updated consistently.

This tests structure and semantics, not just the post-substitution source string.

## 39. Refactoring When Conflicts Arise

When composing two specifications encounters a conflict:

1. Identify the conflicting name and the scope of each declaration.
2. Determine whether the two bindings share an identity or represent different entities.
3. Check the type and schema of each binding.
4. If they are distinct entities, use namespaces or qualified names.
5. If only a short local name is needed, create a unique alias.
6. If variable capture occurs, perform AST-level alpha-renaming.
7. If it is a configuration override, apply published precedence.
8. If it is a logical contradiction, analyze the conditions and data domain.
9. Update references by binding rather than global string replacement.
10. Run resolution, semantic, and compatibility tests.

Renaming only solves identity issues. Do not use renaming to mask logical contradictions or break contracts.

## 40. Common Anti-Patterns

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| Single global short-name registry | Plugins easily collide on names | Namespace by module |
| Picking the first candidate automatically | Outcome depends on load order | Report ambiguous identifier |
| Single-letter aliases in large queries | Hard to trace data sources | Role-based aliases |
| Unrestricted shadowing | Referenced names silently change meaning | Restrict or emit warnings |
| Renaming via search-and-replace | Can rewrite wrong bindings | Rename via AST/symbols |
| Treating `allOf` as inheritance | Misunderstands schema semantics | Treat as intersection of constraints |
| Implicit last-write-wins config override | Hard to reproduce | Explicit precedence |
| Using aliases to change type meaning | Broken type contracts | Real conversions or adapters |
| Mixing name conflicts with unsatisfiable logic | Misleading diagnostics | Classify errors separately |
| Reordering predicates with side effects | Changes behavior | Optimize only pure expressions |

## 41. Design Checklist for Name Scope and Composition

Before publishing a DSL, schema, or composition API, establish:

- Which kinds of identifiers are supported?
- How are scopes nested structurally?
- Is the resolution order deterministic?
- Do namespaces have owners and versions?
- What is the syntax for qualified names?
- What are the scope and lifecycle of aliases?
- Is shadowing allowed?
- Does renaming preserve bindings and avoid capture?
- What are the semantics and precedence of composition operators?
- Is the conflict policy reject, qualify, rename, merge, or override?
- Are name conflicts distinguished from semantic conflicts?
- Do schema references have clear base URIs and dialects?
- Do configuration overlays have merge rules for lists, objects, and nulls?
- Do diagnostics include source locations and candidates?
- Are there tests for ASTs, resolution, semantics, and compatibility?

## Conclusion

Composing specifications requires managing names as part of semantics. Scope defines where an identifier is valid; namespaces distinguish modules; qualified names clarify origins; aliases provide scoped alternative names; shadowing and variable capture must be controlled when nesting or transforming expressions.

When combining SQL, Java Specifications, JSON Schema, DSLs, logic rules, or configurations, define explicit resolution rules, precedence, and conflict policies. Distinguish identity collisions from logical contradictions, rename by binding rather than text, and apply algebraic optimizations only when expressions have pure semantics. These practices keep specifications reusable, composable, and verifiable without relying on load order or engine guesswork.
