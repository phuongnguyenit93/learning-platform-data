# Combining Conditions with AND, OR, and NOT According to Domain Semantics

In declarative programming, a specification often starts with small conditions: an order is paid, a customer is active, a product is in stock, or an address is within the delivery zone. To express a complete business rule, we combine those conditions using AND, OR, and NOT.

Combination seems simple, but its meaning depends on the data domain and the execution engine. SQL has three-valued logic because comparing against NULL can yield UNKNOWN. Java primitive `boolean` only has TRUE or FALSE, whereas `Boolean` can be null. A rule engine or DSL may also define its own way of handling missing values, negation, and evaluation order.

Therefore, you should not mechanically translate an expression between SQL, Java, a constraint engine, and a DSL. First, determine what the business condition means, and then choose a representation that fits the semantics of the engine.

## 1. Start from Atomic Business Conditions

An atomic condition is a small proposition with a clear meaning in the domain. For example, for an order:

- The order has been paid.
- The order has not been cancelled.
- The customer is active.
- The shipping address is inside the service zone.
- The total amount meets the free-shipping threshold.

We can name these conditions:

~~~text
paid
notCancelled
customerActive
insideDeliveryZone
meetsFreeShippingThreshold
~~~

Then describe the rule:

~~~text
eligibleForFreeShipping =
    paid
    AND notCancelled
    AND customerActive
    AND insideDeliveryZone
    AND meetsFreeShippingThreshold
~~~

Condition names help readers understand the domain meaning without rereading the technical details of every field. If an expression only uses names like `flag1`, `flag2`, or `conditionA`, verifying correctness and discussing it with domain experts becomes much harder.

### A Predicate Should Describe an Answerable Question

A good predicate typically:

- Has a name expressing a business property or question.
- Has clear inputs and scope.
- Has clear semantics for null, missing data, or undetermined state.
- Does not mutate data when evaluated.
- Can be tested independently.

For example, `isEligibleForDiscount(order)` is easier to understand than a long expression repeated across multiple endpoints. However, a function name does not replace a specification: you still need to know which values it uses, at what point in time, and how it handles missing data.

## 2. Basic Semantics of AND, OR, and NOT

In two-valued Boolean logic, each condition evaluates to TRUE or FALSE.

### AND

AND is TRUE only when all conditions are TRUE.

| A | B | A AND B |
|---|---|---|
| TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE |
| FALSE | TRUE | FALSE |
| FALSE | FALSE | FALSE |

Example:

~~~text
canShip =
    orderPaid
    AND inventoryReserved
    AND addressValidated
~~~

An order is eligible to ship only when all three conditions are true.

### OR

OR in standard logic is inclusive OR: TRUE if at least one condition is TRUE.

| A | B | A OR B |
|---|---|---|
| TRUE | TRUE | TRUE |
| TRUE | FALSE | TRUE |
| FALSE | TRUE | TRUE |
| FALSE | FALSE | FALSE |

Example:

~~~text
canContactCustomer =
    hasVerifiedEmail
    OR hasVerifiedPhone
~~~

The customer can be contacted if at least one channel is verified. If both email and phone are valid, the expression is still TRUE.

If the business requires exactly one of the two, inclusive OR is not enough. In that case, you must use XOR or an equivalent expression.

### NOT

NOT inverts a Boolean value:

| A | NOT A |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |

Example:

~~~text
orderCanBeEdited =
    NOT orderFinalized
~~~

Negation is only clear when the original condition has a clear meaning. Negating an ambiguous name like `notInvalid` or `notBlocked` easily creates double negatives and forces readers to think backwards.

## 3. Distinguishing OR and XOR

Standard OR accepts one or more true conditions. XOR is TRUE only when exactly one condition is true.

| A | B | A OR B | A XOR B |
|---|---|---|---|
| TRUE | TRUE | TRUE | FALSE |
| TRUE | FALSE | TRUE | TRUE |
| FALSE | TRUE | TRUE | TRUE |
| FALSE | FALSE | FALSE | FALSE |

Examples:

- OR: a customer can verify via email or phone number, and may have both.
- XOR: a request must choose exactly one delivery method: home delivery or store pickup.

An XOR expression for two Boolean conditions can be written as:

~~~text
(A OR B) AND NOT (A AND B)
~~~

In Java:

~~~java
boolean exactlyOne = a ^ b;
~~~

The `^` operator on `boolean` is XOR. However, in business expressions, you should clearly name or comment "exactly one" so it is not confused with standard OR.

With more than two choices, you need to specify "exactly one", "at least one", or "at most one". These are three different contracts.

## 4. Use Parentheses to Express Business Structure

AND usually has higher precedence than OR in many common expression languages, but readers should not have to memorize precedence to understand an important rule.

Example:

~~~text
eligible =
    paid
    AND (digitalDelivery OR storePickup)
    AND customerActive
~~~

The meaning is that the order must be paid, the customer must be active, and at least one of the two delivery methods must be eligible.

If you omit the parentheses:

~~~text
paid AND digitalDelivery OR storePickup AND customerActive
~~~

With AND having higher precedence than OR, the expression is typically interpreted as:

~~~text
(paid AND digitalDelivery)
OR
(storePickup AND customerActive)
~~~

That can be a completely different rule: a `storePickup` order might be accepted even if it has not been paid. Parentheses do not just make code look neat; they define the logical structure.

### Write Expressions by Business Group

Instead of one long line:

~~~text
eligible =
    paid AND notCancelled AND customerActive
    AND (digitalDelivery OR storePickup)
    AND (priorityCustomer OR meetsThreshold)
~~~

you can name the groups:

~~~text
orderIsValid =
    paid AND notCancelled

deliveryMethodSupported =
    digitalDelivery OR storePickup

commercialEligibility =
    priorityCustomer OR meetsThreshold

eligible =
    orderIsValid
    AND customerActive
    AND deliveryMethodSupported
    AND commercialEligibility
~~~

This grouping makes it easier to review and test each part. However, only extract groups when they have domain meaning; there is no need to create intermediate variables for every operator.

## 5. De Morgan's Laws Help Transform Negated Conditions

The two De Morgan's laws:

\[
\neg(A \land B) \equiv (\neg A \lor \neg B)
\]

\[
\neg(A \lor B) \equiv (\neg A \land \neg B)
\]

In words:

- Not both A and B being true is equivalent to at least one of the two conditions being false.
- Neither A nor B being true is equivalent to both A and B being false.

Example:

~~~text
NOT (paymentValid AND addressValid)
~~~

is equivalent to:

~~~text
NOT paymentValid OR NOT addressValid
~~~

An order fails the full validity check if either payment is invalid or the address is invalid.

And:

~~~text
NOT (emailVerified OR phoneVerified)
~~~

is equivalent to:

~~~text
NOT emailVerified AND NOT phoneVerified
~~~

A customer has not verified any channel when both email and phone are unverified.

### Use De Morgan's Laws to Avoid Negating Entire Long Expressions

When an expression has multiple layers of parentheses, you can push NOT inward to subconditions to clarify the failure reasons. De Morgan's laws still hold in SQL's three-valued logic, though the transformed result can still evaluate to UNKNOWN; WHERE continues to filter out rows that do not evaluate to TRUE. Therefore, when transforming expressions, preserve NULL handling and test UNKNOWN cases.

## 6. Domain Negation: Not True Is Different from Unknown

In business domains, a condition can have three states:

- True.
- False.
- Unknown or lacking sufficient data to conclude.

For example, an identity verification date has not been entered yet. That does not prove the customer failed verification; it may simply mean the check has not been performed yet.

Distinguish between:

| Status | Meaning |
|---|---|
| Verified | Evidence of successful verification exists |
| Rejected | Checked and rejected |
| Pending/Unknown | No conclusion yet |

If you collapse Pending and Rejected into FALSE, a negated rule can wrongly accept a case. For example:

~~~text
NOT identityRejected
~~~

is not synonymous with:

~~~text
identityVerified
~~~

When no result exists yet, `NOT identityRejected` may evaluate to true in two-valued logic because "rejected" is false, while `identityVerified` is still false. Predicate names must reflect the exact required condition.

### Explicit State Modeling

Instead of a nullable boolean:

~~~java
Boolean identityVerified;
~~~

you can use an enum:

~~~java
enum VerificationStatus {
    PENDING,
    VERIFIED,
    REJECTED
}
~~~

Then the rule is written clearly:

~~~java
boolean canActivate =
    status == VerificationStatus.VERIFIED;
~~~

Both `PENDING` and `REJECTED` disallow activation, yet the system can display and handle them differently.

## 7. SQL Uses Three-Valued Logic When NULL Is Present

In SQL, a Boolean expression can produce three outcomes:

- TRUE
- FALSE
- UNKNOWN

UNKNOWN typically appears when comparing with NULL:

~~~sql
NULL = 5
NULL <> 5
NULL = NULL
~~~

All of these comparisons evaluate to UNKNOWN, not TRUE or FALSE. NULL represents a missing or unknown value in SQL semantics; it is not an ordinary value that can be compared with equality.

### Partial SQL Truth Table

| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

For NOT:

| A | NOT A |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

An important point: NOT UNKNOWN is still UNKNOWN. Negation does not turn unknown data into proof that the opposite condition is true.

### WHERE Only Keeps Rows Evaluating to TRUE

Example:

~~~sql
SELECT id
FROM orders
WHERE status <> 'CANCELLED';
~~~

If `status` is NULL, the expression `status <> 'CANCELLED'` evaluates to UNKNOWN. `WHERE` does not keep that row because only rows where the condition is TRUE are selected.

If the business wants to include rows with an unassigned status, write it explicitly:

~~~sql
WHERE status IS NULL
   OR status <> 'CANCELLED'
~~~

If the business requires `status` to be defined and different from CANCELLED:

~~~sql
WHERE status IS NOT NULL
  AND status <> 'CANCELLED'
~~~

The two expressions express two different contracts. Choose based on business meaning, not just shorter syntax.

### Use IS NULL Instead of Comparing Equality with NULL

Do not write:

~~~sql
WHERE status = NULL
~~~

Write:

~~~sql
WHERE status IS NULL
~~~

And:

~~~sql
WHERE status IS NOT NULL
~~~

### NOT IN Can Surprise When the Subset Contains NULL

Example:

~~~sql
SELECT customer_id
FROM customers
WHERE customer_id NOT IN (
    SELECT blocked_customer_id
    FROM blocked_customers
);
~~~

If the `blocked_customer_id` set contains NULL, the `NOT IN` result for non-matching values can become UNKNOWN. This can cause the query to return none of the customers that the author expected to be "not in the list".

A form that is usually easier to control:

~~~sql
SELECT c.customer_id
FROM customers c
WHERE c.customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM blocked_customers b
      WHERE b.blocked_customer_id = c.customer_id
  );
~~~

The `IS NOT NULL` condition here explicitly expresses that a missing `customer_id` is not treated as a valid unblocked customer. If the domain allows missing IDs, design specific semantics for them.

### CHECK Constraints and NULL

In SQL, a `CHECK` constraint usually treats an UNKNOWN expression as not violated; it rejects a row when the expression evaluates to FALSE. Therefore:

~~~sql
CHECK (quantity > 0)
~~~

does not necessarily forbid `quantity` from being NULL. If `quantity` must have a value, combine:

~~~sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
~~~

This example shows why AND/NOT and nullability must be understood according to database semantics rather than two-valued Boolean intuition.

## 8. Java Boolean and Predicate Have Different Semantics from SQL

Java primitive `boolean` only has `true` or `false`. However, the wrapper type `Boolean` can be null:

~~~java
Boolean verified = null;
if (verified) {
    // ...
}
~~~

This snippet can throw a `NullPointerException` due to unboxing `null` into `boolean`.

Do not automatically turn `null` into `false` or `true` without defining its domain meaning. If three states are meaningful, use an enum or a result type that explicitly represents Unknown.

### Predicate Composition

Java provides `Predicate` to compose conditions:

~~~java
Predicate<Order> paid =
    order -> order.paymentStatus() == PaymentStatus.PAID;

Predicate<Order> notCancelled =
    order -> order.status() != null
        && order.status() != OrderStatus.CANCELLED;

Predicate<Order> customerActive =
    order -> order.customer() != null
        && order.customer().active();

Predicate<Order> eligible =
    paid.and(notCancelled).and(customerActive);
~~~

`Predicate.and` combines two conditions with AND; `Predicate.or` with OR; `negate` negates the result. These combinators use short-circuiting: if the left side of AND is false, the right side is not called; if the left side of OR is true, the right side is not called.

### Place Guards Before Accessing Potentially Null Data

~~~java
Predicate<Order> hasActiveCustomer =
    order -> order.customer() != null
        && order.customer().active();
~~~

Because of short-circuit AND, `customer().active()` is only called when `customer` is non-null. When using `Predicate` composition, preserve the right order:

~~~java
Predicate<Order> hasCustomer =
    order -> order.customer() != null;

Predicate<Order> customerActive =
    order -> order.customer().active();

Predicate<Order> safePredicate =
    hasCustomer.and(customerActive);
~~~

If you reverse the order, `customerActive` can dereference null before the guard runs.

### Predicates Should Be Pure

Do not write predicates with side effects:

~~~java
Predicate<Order> eligible = order -> {
    auditService.recordEvaluation(order.id());
    return order.total().signum() > 0;
};
~~~

A predicate may be called multiple times, combined into a lazy pipeline, or short-circuited. If auditing is a mandatory requirement, place it in an explicit processing step rather than hiding it inside a condition.

## 9. Evaluation Order and Short-Circuiting

AND and OR usually short-circuit in Java and many expression languages:

- `A AND B`: if A is FALSE, B does not need to be evaluated.
- `A OR B`: if A is TRUE, B does not need to be evaluated.

This can save cost or avoid accessing nonexistent values. For example:

~~~java
boolean allowed =
    user != null
    && user.isActive()
    && permissionService.hasPermission(user, "ORDER_READ");
~~~

If `user` is null, the subsequent conditions do not run.

However, do not rely on evaluation order to guarantee side effects. For example:

~~~java
isAuthorized(user) && recordAudit(user)
~~~

If `isAuthorized` returns false, `recordAudit` does not run. If the order is swapped, the audit runs even when denied. This is different business behavior hidden inside a Boolean expression.

Separate them:

~~~java
boolean authorized = isAuthorized(user);
recordAuthorizationAttempt(user, authorized);

if (!authorized) {
    throw new AccessDeniedException();
}
~~~

Conditions should answer questions; side-effect commands should live in separate statements with clear ordering and error semantics.

### Not Every Rule Engine Guarantees Java-Like Ordering

Java `&&` and `||` have defined short-circuit semantics. A DSL, SQL optimizer, or constraint engine may optimize and reorder evaluations if semantics allow. Therefore, do not use the written order of conditions to orchestrate side effects or assume an expensive function will always be called last.

If evaluation order is a business requirement, use a workflow/sequence structure with an explicit ordering contract rather than relying on AND/OR.

## 10. Combining Conditions in Validation and Constraints

A single constraint usually checks one property:

~~~java
@NotBlank
private String customerName;

@Positive
private BigDecimal amount;
~~~

A larger rule may require multiple conditions to hold together:

~~~text
validPayment =
    amountPositive
    AND currencySupported
    AND paymentMethodEnabled
~~~

In Jakarta Bean Validation, constraint composition combines composing constraints with AND by default. For example, a composite annotation can attach `@NotNull`, `@Pattern`, and `@Size` to express a valid reference code.

OR composition is not a uniformly portable feature across all providers. Some providers offer extensions to compose with OR/ALL_FALSE; if portability is required, write a custom `ConstraintValidator` that expresses the condition explicitly.

### Cross-Field Rules

A class-level validator can express:

~~~text
validDateRange =
    startDatePresent
    AND endDatePresent
    AND startDate <= endDate
~~~

However, null handling must be defined. If the validator returns true when a date is null to delegate null checks to `@NotNull`, that is an intentional contract. If the validator itself treats null as invalid, avoid duplicate redundant errors.

### Constraint Groups Do Not Replace Logical Operators

Validation groups select which set of constraints runs. A group sequence determines the order among groups and can stop later groups if an earlier group fails. They do not turn AND into OR.

Distinguish between:

- Composition: multiple conditions forming one constraint.
- Group: selecting a set of constraints.
- Group sequence: ordering sets of constraints.
- Cascade: traversing deeper into an object graph.

## 11. Quantifiers Over Collections: ALL, ANY, and NONE

When a rule applies to a list, determine whether it speaks about all elements, at least one element, or no elements.

- ALL: every element satisfies the predicate.
- ANY: at least one element satisfies the predicate.
- NONE: no element satisfies the predicate.

Examples:

~~~text
allItemsAvailable =
    ALL item IN order.items: item.available

hasGiftEligibleItem =
    ANY item IN order.items: item.giftEligible

noRestrictedItem =
    NONE item IN order.items: item.restricted
~~~

In Java Streams:

~~~java
boolean allAvailable =
    items.stream().allMatch(Item::available);

boolean anyGiftEligible =
    items.stream().anyMatch(Item::giftEligible);

boolean noRestrictedItem =
    items.stream().noneMatch(Item::restricted);
~~~

### Empty Collections Have Specific Semantics

According to quantifier logic:

- ALL over an empty set is TRUE.
- ANY over an empty set is FALSE.
- NONE over an empty set is TRUE.

Java Streams follow the same rules for `allMatch`, `anyMatch`, and `noneMatch`. This often surprises developers:

~~~java
List<Item> items = List.of();

items.stream().allMatch(Item::available); // true
items.stream().anyMatch(Item::available); // false
items.stream().noneMatch(Item::restricted); // true
~~~

If the business requires at least one item and all items to be available, write both conditions:

~~~java
boolean valid =
    !items.isEmpty()
    && items.stream().allMatch(Item::available);
~~~

Do not assume ALL automatically checks that the collection is non-empty.

### Quantifiers and Negation

Equivalence laws:

\[
\neg(\forall x \in S,\ P(x))
\equiv
\exists x \in S,\ \neg P(x)
\]

\[
\neg(\exists x \in S,\ P(x))
\equiv
\forall x \in S,\ \neg P(x)
\]

In other words:

- Not all items being available is equivalent to there existing at least one unavailable item.
- No restricted item existing is equivalent to all items being unrestricted.

These transformations are useful when translating a rule describing an entire collection into a way to find violating elements.

## 12. Put Domain Semantics into Predicate Names

An expression can be mathematically correct yet business-wrong if the predicate is poorly defined.

Example:

~~~text
eligibleForRefund =
    NOT refundBlocked
~~~

This is only safe if `refundBlocked` has strict two-state semantics and all unknown cases are handled properly. If refund status can be `PENDING`, `APPROVED`, or `REJECTED`, an explicit enum is clearer:

~~~java
enum RefundStatus {
    PENDING,
    APPROVED,
    REJECTED
}

boolean eligibleForRefund =
    refundStatus == RefundStatus.APPROVED;
~~~

Another example:

~~~text
NOT customerInactive
~~~

is not necessarily synonymous with `customerActive` if there are also `pending` or `suspended` states.

Define predicates by the required positive condition rather than merely negating an opposite condition.

### Use Domain States Instead of Disjoint Booleans

A design like:

~~~java
boolean paid;
boolean cancelled;
boolean refunded;
~~~

can permit invalid combinations such as `paid=false, cancelled=true, refunded=true`. An enum or state machine can express allowed states and valid transitions more clearly.

Booleans fit truly independent attributes. If values represent mutually exclusive states or ordered transitions, model them with an appropriate domain type.

## 13. The Same Rule Across SQL, Java, and DSL

Suppose the rule "order eligible for free shipping" is:

- Paid.
- Not cancelled.
- Customer is active.
- Total meets the threshold or customer is a priority member.
- Delivery method is home delivery or store pickup.

### Representation in SQL

~~~sql
SELECT o.id
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.payment_status = 'PAID'
  AND o.order_status <> 'CANCELLED'
  AND c.active = TRUE
  AND (
      o.total >= :free_shipping_threshold
      OR c.priority_member = TRUE
  )
  AND o.delivery_method IN ('HOME', 'STORE_PICKUP');
~~~

You must decide how to handle NULL in `order_status`, `active`, `total`, and `priority_member`. If fields are mandatory, the schema should use `NOT NULL`. If missing values are allowed, the query must express the semantics explicitly.

For example, a NULL `order_status` will not pass `<> 'CANCELLED'` because the result is UNKNOWN. That may be correct if an undetermined status is not eligible for shipping.

### Representation in Java

~~~java
Predicate<Order> paid =
    order -> order.paymentStatus() == PaymentStatus.PAID;

Predicate<Order> notCancelled =
    order -> order.status() != null
        && order.status() != OrderStatus.CANCELLED;

Predicate<Order> amountOrPriority =
    order -> (order.total() != null
            && order.total().compareTo(threshold) >= 0)
        || (order.customer() != null
            && order.customer().priorityMember());

Predicate<Order> supportedDelivery =
    order -> order.deliveryMethod() == DeliveryMethod.HOME
        || order.deliveryMethod() == DeliveryMethod.STORE_PICKUP;

Predicate<Order> eligible =
    paid.and(notCancelled)
        .and(order -> order.customer() != null
            && order.customer().active())
        .and(amountOrPriority)
        .and(supportedDelivery);
~~~

In the Java example, null is excluded from eligibility via explicit guards. If you omit the guard and write `status != OrderStatus.CANCELLED`, Java returns `true` when `status` is null; SQL with `status <> 'CANCELLED'` yields UNKNOWN and excludes the row in `WHERE`. This is a difference that must be handled intentionally when porting policies between engines.

### Representation in a DSL

~~~yaml
rule: free-shipping-eligibility
all:
  - equals:
      path: paymentStatus
      value: PAID
  - not:
      equals:
        path: orderStatus
        value: CANCELLED
  - equals:
      path: customer.active
      value: true
  - any:
      - greaterThanOrEqual:
          path: total
          value: $freeShippingThreshold
      - equals:
          path: customer.priorityMember
          value: true
  - in:
      path: deliveryMethod
      values: [HOME, STORE_PICKUP]
~~~

This is an illustrative DSL, not a standard schema of a specific product. The engine needs to define:

- Is a nonexistent path treated as UNKNOWN, FALSE, or an error?
- Does `not` over a missing value return UNKNOWN?
- Do `all` and `any` handle empty collections according to quantifier logic?
- Are enum comparisons case-sensitive?
- When is the `threshold` variable bound and validated?
- Are functions with side effects allowed in expressions?

Without these rules, the same DSL can be interpreted differently by different engines.

## 14. Decision Tables Help Verify Condition Combinations

For critical rules, a decision table can be easier to review than a long expression.

Example free-shipping policy:

| Paid | Customer active | Threshold met | Priority member | Free shipping |
|---|---|---|---|---|
| FALSE | any | any | any | FALSE |
| TRUE | FALSE | any | any | FALSE |
| TRUE | TRUE | TRUE | FALSE | TRUE |
| TRUE | TRUE | FALSE | TRUE | TRUE |
| TRUE | TRUE | FALSE | FALSE | FALSE |

The table above does not yet include delivery method and cancellation status; those conditions can be added as columns or separated into a mandatory group. Splitting into groups prevents combinations from growing too quickly.

### Decision Tables and Truth Tables Have Different Roles

- A truth table tests the semantics of logical operators.
- A decision table describes business outcomes based on input conditions.

A truth table can prove that `A AND B` is true when both are true. A decision table answers "when does an order get free shipping?" in the business context.

## 15. Testing Condition Composition

Do not test only a few happy-path cases. An expression with multiple AND/OR/NOT operators needs branch and boundary testing.

### Testing Each Atomic Condition

For example:

- `paid` returns false when unpaid.
- `customerActive` returns false when the customer is disabled.
- `meetsThreshold` returns true right at the threshold.
- `supportedDelivery` returns false for unsupported methods.

When small predicates are correct, finding bugs in the composed expression is easier.

### Truth-Table Testing

For an expression:

~~~text
(A AND B) OR (C AND NOT D)
~~~

you can generate all 16 combinations of the four Boolean variables and compare the implementation's results against the expected truth table. With a larger number of variables, use property-based testing or test against a decision table instead of writing every combination manually.

### Testing NULL/UNKNOWN

For SQL:

- NULL fields in equality/inequality conditions.
- NOT on an UNKNOWN comparison.
- IN/NOT IN when the subset contains NULL.
- CHECK constraints with NULL fields.
- LEFT JOIN producing NULL on the unmatched side.

For Java:

- Null `Boolean` wrapper.
- Null object reference.
- `Optional.empty()`.
- Empty collection.
- Enum in PENDING/UNKNOWN state.

### Testing Quantifiers

- ALL on an empty set.
- ANY on an empty set.
- NONE on an empty set.
- One failing element in a large collection.
- Null elements if the container allows them.

### Equivalence Testing Across Engines

If the same policy is executed in both SQL and Java, build a shared input suite and compare the results. Cases with NULL or missing data usually surface semantic differences earliest.

Do not test only normal data, because when every field is populated, three-valued SQL and two-valued Java often produce the same result.

## 16. Common Design Pitfalls

### Forgetting Parentheses Around OR

An ungrouped OR can cause a mandatory condition to be bypassed in one branch. Use parentheses according to the business structure.

### Using NOT Instead of Explicit Domain States

`NOT rejected` is not necessarily `verified`. `NOT inactive` is not necessarily `active` if `pending` or `suspended` states exist.

### Treating NULL as FALSE Everywhere

SQL uses UNKNOWN; Java `Boolean` can be null and cause unboxing errors; a DSL may have its own semantics. Decide explicitly how missing/unknown values are handled.

### Using NOT IN with a Set Containing NULL

UNKNOWN can cause a query to exclude far more rows than expected. Check nullability or use `NOT EXISTS` with explicit conditions.

### Confusing OR with XOR

OR allows multiple conditions to be true simultaneously. If exactly one choice is required, express XOR or an equivalent constraint.

### Putting Side Effects Inside Predicates

Short-circuiting, lazy evaluation, and engine optimizations can cause side effects not to run, to run fewer times, or to run in an unexpected order. Predicates should be pure.

### Forgetting Empty-Set Semantics

`allMatch` on an empty set is true; `anyMatch` is false. If the business requires at least one element, add a non-empty collection check.

### Translating Expressions Between Engines Without Testing

SQL, Java, and DSLs can differ in null handling, type coercion, string comparison, date/time handling, and precedence. Use a shared test suite to verify equivalence.

## 17. Workflow for Building a Composed Specification

When writing a business rule with AND, OR, and NOT, follow this sequence:

1. Write the requirement in domain language rather than starting from syntax.
2. Break the requirement into clearly named atomic conditions.
3. Identify mandatory conditions, alternative conditions, and exclusion conditions.
4. Decide whether OR is inclusive or requires XOR/exactly-one.
5. Define how missing, null, unknown, and pending states are handled.
6. Group expressions with parentheses according to business structure.
7. Choose semantics matching SQL, Java, the constraint engine, or the DSL.
8. Keep predicates pure and place side effects in a separate execution step.
9. Check collection quantifiers and empty-set cases.
10. Build a decision table/truth table for critical branches.
11. Test boundary cases and cross-check across engines if applicable.
12. Document the DSL/provider version along with precedence and null semantics.

### Review Checklist

- Does each predicate's name accurately express the domain concept?
- Does AND truly require all conditions to be true?
- Should OR be inclusive OR, or does the business require exactly one?
- Does NOT negate the right condition and the right state?
- Do parentheses express the mandatory and alternative groups accurately?
- Is NULL/UNKNOWN handled intentionally?
- Are `rejected` and `pending`/`unknown` distinguished?
- Do empty collections produce business-correct results?
- Does any predicate have side effects or depend on call order?
- Does the execution engine have different semantics from the language where the expression was written?
- Are there tests for every branch and boundary case?

## Conclusion

AND, OR, and NOT are the foundational operations for composing specifications, but their final meaning must follow domain semantics and engine semantics. AND requires every condition to be true; standard OR accepts at least one condition; XOR requires exactly one; NOT only negates the conclusion that the underlying condition actually expresses. SQL has TRUE, FALSE, and UNKNOWN when encountering NULL, whereas Java primitive `boolean` has two values and `Boolean` can be null. Collection quantifiers also have specific rules for empty sets. Name predicates after the domain, use parentheses to show structure, model unknown states explicitly, keep conditions pure, and test truth tables and decision tables on actual engines. When you do, a specification composed of many conditions remains readable, verifiable, and faithful to its meaning across multiple layers.
