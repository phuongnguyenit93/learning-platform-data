# Short-Circuit Evaluation in AND, OR Expressions

In **VALIDATION_TESTING_TEST_DESIGN**, conditional expressions often combine multiple checks to decide whether an action should be executed. Some languages evaluate operands using short-circuiting: once the outcome of the entire expression is already determined, the remaining part is not evaluated. This mechanism avoids unnecessary work and can protect a program from accessing invalid data. However, if tests check only the final result without paying attention to skipped operands, the team can miss defects involving call order, side effects, exceptions, or guard conditions.

This lesson focuses on short-circuiting in AND and OR, how to predict which operands are evaluated, how to write tests verifying both executed and skipped branches, and the relationship with statement, branch, condition coverage, and MC/DC.

## 1. What Is Short-Circuit Evaluation?

Short-circuit evaluation is a mechanism that stops evaluating a logical expression as soon as the overall expression's result is already determined, without computing the remaining operands.

For an expression with two conditions A and B:

- **A AND B:** if A is false, the entire expression is definitely false; B does not need to be evaluated.
- **A OR B:** if A is true, the entire expression is definitely true; B does not need to be evaluated.

This rule is commonly used in conditional expressions with left-to-right evaluation order. However, exact details must rely on the specific language and expression type; never assume every language or query engine guarantees the same order.

### AND with Short-Circuiting

| A | Is B Evaluated? | Result of A AND B |
|---|---|---|
| false | No | false |
| true | Yes | B |

When A is false, the outcome is already false regardless of B's value. Therefore, operand B is skipped.

### OR with Short-Circuiting

| A | Is B Evaluated? | Result of A OR B |
|---|---|---|
| true | No | true |
| false | Yes | B |

When A is true, the outcome is already true regardless of B's value. Therefore, operand B is skipped.

Short-circuiting is runtime execution behavior, not merely algebraic simplification. If B calls a function, reads a property, accesses a service, or can throw an exception, whether B is evaluated directly affects observable behavior.

## 2. Truth Table and Evaluation Paths

With two Boolean conditions, the complete truth table is as follows:

| A | B | A AND B | Is B Evaluated in AND? | A OR B | Is B Evaluated in OR? |
|---|---|---|---|---|---|
| false | false | false | No | false | Yes |
| false | true | false | No | true | Yes |
| true | false | false | Yes | true | No |
| true | true | true | Yes | true | No |

This table shows:

- AND skips B in both cases where A is false.
- OR skips B in both cases where A is true.
- B is evaluated only when A is not enough to determine the result.

A test suite that checks only return values may fail to prove that B was actually skipped. For instance, if B returns true without side effects, tests may produce the exact same result even if B ran. To verify short-circuiting, observe calls to B or construct scenarios where B causes a different outcome if evaluated.

## 3. How AND and OR Are Written Across Languages

Operator names and result types can differ by language:

| Language | Short-Circuit AND | Short-Circuit OR | Notes |
|---|---|---|---|
| JavaScript | **&&** | **||** | Returns one of the operands, not necessarily boolean |
| Java | **&&** | **||** | Operands must be boolean; **&** and **|** can evaluate both sides |
| C/C++ | **&&** | **||** | Distinguish from bitwise operators **&** and **|** |
| Python | **and** | **or** | Returns one of the operands based on truthiness |
| C# | **&&** | **||** | Distinguish from non-short-circuit boolean operators **&** and **|** |

In JavaScript, **&&** returns the first falsy operand or the last operand if all are truthy. **||** returns the first truthy operand or the last operand if none are truthy. Hence, the result is not necessarily `true` or `false`.

~~~js
const name = user && user.profile && user.profile.displayName;
const label = input || "Default";
~~~

In the first example, `name` can be `null`, `undefined`, or the `displayName` value. In the second example, `label` can be `input` itself or the default string. If the contract requires a boolean, convert explicitly using `Boolean(...)` or an appropriate boolean comparison.

### Do Not Confuse Logical Operators with Bitwise Operators

**&&** and **||** normally short-circuit in the languages listed above. **&** and **|** are typically bitwise AND/OR or boolean operations that evaluate both operands. Using the wrong operator can cause a function call on the right-hand side to run even when the left-hand side already determined the result.

Tests must examine the exact language syntax and data types. Do not infer short-circuiting merely because an expression contains the words AND or OR in a business document.

## 4. AND: Guarding Operations with Preceding Conditions

Applications commonly use AND to check safety conditions before performing an operation that could fail:

~~~js
function canReadProfile(user, permissionService) {
  return user != null &&
    user.isActive === true &&
    permissionService.canRead(user.id);
}
~~~

In JavaScript, `user != null` here intentionally catches both `null` and `undefined`. If `user` does not exist, the two subsequent operands are skipped. If `user` exists but is inactive, the `permissionService` call is also skipped.

Important tests:

| Test | User | isActive | Permission Service | Result | Service Call |
|---|---|---|---|---|---|
| T1 | null | — | — | false | Not called |
| T2 | undefined | — | — | false | Not called |
| T3 | Present | false | Could return true | false | Not called |
| T4 | Present | true | Returns false | false | Called once |
| T5 | Present | true | Returns true | true | Called once |

T1 through T3 verify that preceding guards prevent unnecessary access or dependency calls. T4 and T5 verify the final operand is evaluated when preceding conditions pass.

If tests check only the `false` outcome in T1 and T3, they might miss `permissionService` being called erroneously. Use spies/mocks or call counters to verify right-hand side effects.

## 5. OR: Using the First Condition to Decide on Fallback

OR is commonly used when one condition suffices for acceptance or when selecting a fallback value:

~~~js
function canUseCachedResult(cache, request) {
  return cache.hasFreshValue(request.key) ||
    request.allowRemoteLookup;
}
~~~

If the cache has fresh data, the right-hand side needs no evaluation. If the cache lacks fresh data, the system checks remote lookup permission.

Another example:

~~~js
const displayName = profile.nickname || profile.legalName;
~~~

If `nickname` is truthy, `legalName` is not read due to short-circuiting. If `nickname` is falsy, `legalName` is used. Remember that in JavaScript, `0`, `false`, and empty strings are all falsy; **||** may replace them with the fallback even when they are valid business values.

### Distinguishing OR from Nullish Coalescing

If you only want a fallback when a value is `null` or `undefined`, JavaScript provides the **??** operator:

~~~js
const timeoutA = configuredTimeout || 3000;
const timeoutB = configuredTimeout ?? 3000;
~~~

If `configuredTimeout` is `0`, `timeoutA` gets `3000` while `timeoutB` keeps `0`. This is an important business difference when `0` is a meaningful value.

**??** also short-circuits under nullish rules, but is not synonymous with OR. Tests must verify fallback policy for `null`, `undefined`, `0`, `false`, and empty strings whenever those values can appear.

## 6. Short-Circuiting and Evaluation Order

In languages that specify left-to-right short-circuit evaluation, the left-hand operand is evaluated first. This has consequences:

- Safe or cheap conditions can be placed first.
- Later conditions run only when earlier conditions permit.
- Exceptions on the right-hand side do not occur if the right-hand side is skipped.
- Side effects on the right-hand side also do not occur if the right-hand side is skipped.
- Changing operand order can alter runtime behavior even if the expressions are equivalent in pure logic.

Example:

~~~js
if (items.length > 0 && items[0].isAvailable) {
  addToCart(items[0]);
}
~~~

If `items` is a valid empty array, the right-hand side does not run so the first element is not accessed. However, if `items` can be `null`, the first condition must also guard against that case:

~~~js
if (items != null && items.length > 0 && items[0].isAvailable) {
  addToCart(items[0]);
}
~~~

Do not reverse the order to `items[0].isAvailable && items.length > 0`; the access operation could fail before the length check runs.

### Evaluation Order Is Not Always Guaranteed by the Language

Many programming languages explicitly guarantee short-circuiting and evaluation order for logical operators. In SQL, however, the query optimizer may transform or reorder how conditions are evaluated; do not rely on the written order in a `WHERE` clause to guard an operation that could error.

If a conversion or division needs protection in SQL, use safe expressions or constructs guaranteed by the database engine for that purpose. Check the specific runtime/engine documentation before writing tests that rely on evaluation order.

## 7. Side Effects in Skipped Operands

A logical expression may call functions, write logs, increment counters, send requests, or modify state. If that side is short-circuited, the side effects do not occur.

Example:

~~~js
let auditCalls = 0;

function recordAudit() {
  auditCalls += 1;
  return true;
}

const allowed = isAuthenticated && recordAudit();
~~~

When `isAuthenticated` is `false`, `recordAudit` is not called and `auditCalls` stays unchanged. When `isAuthenticated` is `true`, `recordAudit` is called.

In production code, placing side effects inside conditional expressions can make behavior hard to read. If an action must always happen, extract it into an explicit statement rather than relying on operand evaluation.

### What to Check

- When the right-hand side is skipped, dependencies are not called.
- No requests are sent or data written when the left condition already decides the outcome.
- Counters are not incremented and audits are not recorded outside policy.
- When the right-hand side is evaluated, side effects happen the exact number of times expected.
- Retries or re-evaluations of the expression do not cause unexpected duplicate side effects.

## 8. Exceptions in the Right-Hand Operand

Short-circuiting can prevent an exception from being thrown if the expression does not need to evaluate the right-hand side:

~~~js
function isAllowed(user, policy) {
  return user != null && policy.check(user.id);
}
~~~

If `user` is `null` or `undefined`, `policy.check` is not called. If `user` exists, `policy.check` may return a result or throw an exception.

Tests must separate:

| Case | Expected Result |
|---|---|
| Missing user | `false`; `policy.check` is not called |
| User exists, policy returns true | `true` |
| User exists, policy returns false | `false` |
| User exists, policy throws error | Exception is handled/propagated per contract |

Do not write a test solely to prove no exception happens when `user` is missing; verify `policy` was actually not called. Likewise, do not swallow right-hand exceptions when the right-hand side was evaluated, unless the contract explicitly specifies doing so.

## 9. Expressions with More Than Two Conditions

With an AND chain:

~~~js
const eligible =
  account != null &&
  account.isActive &&
  account.balance >= amount &&
  riskService.isApproved(account.id);
~~~

Conditions are evaluated from left to right in JavaScript. Any `false` condition causes all subsequent conditions to be skipped.

With an OR chain:

~~~js
const shouldBlock =
  isSuspended(user) ||
  hasExpiredCredential(user) ||
  riskService.isBlocked(user.id);
~~~

The first `true` condition causes subsequent conditions to be skipped.

### Building Tests for an AND Chain

For `A AND B AND C`, a baseline test suite traversing each stop point and the success path:

| Test | A | B | C | Conditions Evaluated |
|---|---|---|---|---|
| A1 | false | — | — | A |
| A2 | true | false | — | A, B |
| A3 | true | true | false | A, B, C |
| A4 | true | true | true | A, B, C |

The `—` symbol means the condition is not evaluated. A1 verifies B and C are skipped; A2 verifies C is skipped; A3 and A4 traverse the full chain.

### Building Tests for an OR Chain

For `A OR B OR C`:

| Test | A | B | C | Conditions Evaluated |
|---|---|---|---|---|
| O1 | true | — | — | A |
| O2 | false | true | — | A, B |
| O3 | false | false | true | A, B, C |
| O4 | false | false | false | A, B, C |

O1 verifies B and C are skipped; O2 verifies C is skipped; O3 and O4 traverse the full chain.

These tables assume conditions can be set independently and each can return `true` or `false` as needed. If conditions depend on each other, determine suitable data to produce each feasible path.

## 10. Short-Circuiting and Statement/Branch/Condition Coverage

Short-circuiting leaves some conditions unevaluated during a single run. Understand precisely what coverage is measuring:

- **Statement coverage:** to what extent statements or expressions are executed according to the tool.
- **Branch/decision coverage:** whether `true` and `false` outcomes of the decision were traversed.
- **Condition coverage:** whether each component condition took both `true` and `false`.
- **Condition/decision coverage:** combining decision and condition coverage.
- **MC/DC:** whether each condition can independently change the decision outcome.

A decision `A AND B` can return `false` when `A` is `false` without `B` ever being evaluated. That does not prove `B` received `false`. To test `B`, a test with `A` true and `B` false is needed.

### Short-Circuit Evaluation Coverage

When execution behavior must be verified, track separately:

- Which conditions are evaluated.
- Which conditions are skipped.
- Whether each evaluated condition produces both `true` and `false`.
- Whether the final decision takes both `true` and `false`.

Some tools provide specific metrics or modes for short-circuit/condition coverage; naming and definitions can vary. Do not equate a metric with MC/DC unless the tool explicitly defines it that way.

## 11. MC/DC with AND and OR Expressions

MC/DC (Modified Condition/Decision Coverage) requires proving each component condition can independently change the decision outcome while remaining conditions are appropriately controlled. Short-circuiting affects how test pairs are built because a condition may go unevaluated in one member of the pair.

For `A AND B`, illustrative pairs:

| Objective | Test 1 | Test 2 | Changing Condition | Decision Outcome |
|---|---|---|---|---|
| Effect of A | A=true, B=true | A=false, B=true | A | true → false |
| Effect of B | A=true, B=true | A=true, B=false | B | true → false |

In the pair testing A, B has the same intended logical value yet is not evaluated when A is false due to short-circuiting. Whether this pair is accepted depends on the MC/DC criterion and masking rules applied by the standard/tool.

For `A OR B`:

| Objective | Test 1 | Test 2 | Changing Condition | Decision Outcome |
|---|---|---|---|---|
| Effect of A | A=false, B=false | A=true, B=false | A | false → true |
| Effect of B | A=false, B=false | A=false, B=true | B | false → true |

Do not merely count how many times a condition is true and false. Build test pairs proving the condition has an independent effect on the decision, and confirm how the tool/standard treats conditions masked by short-circuiting.

## 12. Ordering Conditions: Safety, Cost, and Meaning

Because evaluation order can determine which operands execute, condition order must be designed deliberately.

Commonly useful principles:

- Place null/existence checks before property access.
- Place cheap, early-rejecting conditions before expensive ones, provided doing so does not alter the contract.
- Place permission or safety checks before actions that depend on permissions.
- Avoid calling external services or performing side effects inside expressions if they can be cleanly separated.
- Do not reorder solely to optimize performance when operands have side effects or can throw exceptions.

Example:

~~~js
const canProceed =
  request != null &&
  request.userId != null &&
  authorizationService.canAccess(request.userId) &&
  resourceService.isAvailable(request.resourceId);
~~~

This order prevents calling `authorization` when `request` or `userId` is missing. It also calls `resourceService` only after permissions pass. If business rules require checking resource availability before permissions, or hiding resource existence, the order must follow confirmed security policy.

### Optimizations Must Not Alter Meaning

An expensive condition can be placed after a cheap guard, but only when both conditions are interchangeable in business meaning and side effects. If a condition writes an audit log or accesses an external system, reordering can alter evidence, errors, and observable timing.

Measure actual performance before optimizing. Short-circuiting is not a reason to hide multiple business actions inside a complex expression.

## 13. Testing Falsy/Truthy Values and Missing Data

In JavaScript and Python, **&&/||** or **and/or** operate on truthiness, not solely booleans. This creates cases that are easily missed:

| Value | JavaScript Truthiness | Can It Be Valid Data? |
|---|---|---|
| false | Falsy | Yes |
| 0 | Falsy | Yes |
| -0 | Falsy | Yes |
| NaN | Falsy | Depends on data domain |
| Empty string | Falsy | Potentially yes |
| null | Falsy | Can indicate missing |
| undefined | Falsy | Typically unprovided |
| Empty array | Truthy | Yes |
| Empty object | Truthy | Yes |

If the requirement is to fall back only when a value is missing, **value || fallback** can fail when `0`, `false`, or empty string is valid. Consider explicit `null`/`undefined` checks or **??** in JavaScript.

In Java, **&&** and **||** require booleans and do not apply JavaScript-style truthiness tables. In Python, empty lists, empty dicts, and `0` are falsy. Tests must use the rules of the actual language rather than importing assumptions from another language.

## 14. Common Mistakes When Designing Short-Circuit Tests

1. **Checking only the final result.** Failing to verify whether the right-hand side was skipped.
2. **Using mocks that return harmless values.** If the right-hand side is mistakenly called, tests may still PASS.
3. **Not testing exceptions on the right-hand side.** Missing errors triggered even when the left condition already determined the result.
4. **Reversing guard order.** Can cause null dereferences, unauthorized data access, or redundant dependency calls.
5. **Confusing && with &.** The right-hand side may always be evaluated when using a non-short-circuit operator.
6. **Using || improperly for default values.** Values `0`, `false`, and empty strings can be overwritten.
7. **Assuming all languages share the same order.** SQL and some declarative expressions may be optimized differently.
8. **Grouping too many conditions together.** Hard to see which condition was skipped and which test proves each branch.
9. **Confusing condition coverage with MC/DC.** Each condition taking true/false does not prove independent effect.
10. **Ignoring side effects.** Audits, requests, data updates, or counters may execute the wrong number of times.
11. **Not testing the full success path.** Tests focus only on false guards while omitting the case where all conditions pass.
12. **Relying on evaluation order in unguaranteed environments.** Can produce flaky tests or implementation-dependent behavior.

## 15. Sample Test Suite for AND and OR

For each expression, identify:

- Value of each condition.
- Which conditions are actually evaluated.
- Outcome of the entire expression.
- Which dependencies or side effects are invoked.
- Which exceptions may arise if an operand is evaluated.

### Example Test for AND

~~~text
ID: TC-SC-AND-001
Expression: isUserPresent(user) AND hasPermission(user)

Test A:
  user = null
  Expected:
    - Result false.
    - hasPermission is not called.

Test B:
  user exists
  isUserPresent = true
  hasPermission = false
  Expected:
    - Result false.
    - hasPermission is called exactly once.

Test C:
  user exists
  isUserPresent = true
  hasPermission = true
  Expected:
    - Result true.
    - hasPermission is called exactly once.
~~~

### Example Test for OR

~~~text
ID: TC-SC-OR-001
Expression: hasValidCache(key) OR fetchFromRemote(key)

Test A:
  Valid cache
  Expected:
    - Result true.
    - fetchFromRemote is not called.

Test B:
  Invalid cache
  Remote returns true
  Expected:
    - Result true.
    - fetchFromRemote is called exactly once.

Test C:
  Invalid cache
  Remote returns false
  Expected:
    - Result false.
    - fetchFromRemote is called exactly once.
~~~

### Example Test When Right-Hand Side Throws an Exception

~~~text
ID: TC-SC-ERR-001
Expression: user != null AND policy.check(user.id)

Test A:
  user = null
  policy.check configured to throw an exception if called
  Expected:
    - Result false.
    - No exception.
    - policy.check is not called.

Test B:
  user exists
  policy.check throws PolicyUnavailableError
  Expected:
    - Exception is handled or propagated per contract.
    - Not turned into an allow result.
~~~

These examples use illustrative function names. In real tests, use spies/mocks or dependency injection to observe call counts while verifying outcomes and side effects.

## 16. Checklist Before Finalizing Short-Circuit Tests

- [ ] Language/runtime and short-circuiting operators are identified.
- [ ] Guaranteed evaluation order in that environment is confirmed.
- [ ] Each AND expression has tests for A false, B false, and both true.
- [ ] Each OR expression has tests for A true, B true, and both false.
- [ ] Skipped operands are verified not to be called.
- [ ] Evaluated operands are tested for both true and false outcomes.
- [ ] Right-hand exceptions are tested when the right-hand side is actually evaluated.
- [ ] Side effects and dependency call counts are verified.
- [ ] Guards protecting null, state, and permissions are ordered properly.
- [ ] Language-specific falsy/truthy behavior and default values are tested.
- [ ] Logical operators are not confused with bitwise or non-short-circuit operators.
- [ ] Condition coverage and MC/DC are clearly distinguished.
- [ ] Do not rely on evaluation order not guaranteed by SQL/runtime.
- [ ] Every branch has expected results and observable evidence.

## 17. Applied Exercise

A feature allows users to download a document when the expression is satisfied:

~~~js
user != null &&
user.isActive &&
document != null &&
document.isReadable &&
permissionService.canDownload(user.id, document.id)
~~~

Perform the following:

1. List the evaluation order and which conditions are skipped when each preceding condition returns `false`.
2. Create tests for null user, inactive user, null document, unreadable document, and denied download permission.
3. Create a test for the case where all conditions pass.
4. Use a spy to verify `permissionService` is called only when all four preceding conditions pass.
5. Configure `permissionService` to throw an error and verify the error occurs only when the call is made.
6. Assess whether the check order between permission and document readability matches security policy.
7. Cross-check the test suite against branch coverage, condition coverage, and MC/DC if required in scope.
8. Write an additional OR example using cache and remote fallback; verify remote is skipped when cache is valid.

**Self-assessment criteria:** Accurately predict evaluated conditions; prove skipped operands; verify outcomes and side effects; handle exceptions properly; do not rely on wrong language assumptions; include tests for both deny and success paths.

Short-circuit evaluation tightly couples logical results and execution flow to operand order. By testing outcomes, evaluated conditions, skipped conditions, and side effects, teams can verify guards operate safely, avoid redundant dependency calls, and evaluate coverage accurately against actual behavior.
