# Switch Statement and Switch Expression

## 1. The role of switch in control flow

**switch** is used to select an execution branch based on the value or form of an expression. This construct fits well when a variable has multiple discrete cases, such as HTTP status codes, transaction types, CLI commands, days of the week, or order statuses.

Java currently has two main forms:

- **Switch statement**: a control-flow statement. It executes the matching branch but does not produce a value to assign directly to a variable.
- **Switch expression**: an expression that evaluates to a result. It selects a branch and produces a value that can be assigned, returned, or combined within another expression.

~~~mermaid
flowchart TD
    A[Selector expression] --> B{Select matching case}
    B -->|switch statement| C[Execute branch]
    B -->|switch expression| D[Evaluate branch and produce value]
    C --> E[Continue program flow]
    D --> F[Assign, return, or combine value]
~~~

Switch expressions were standardized in Java 14. Pattern matching in switch was standardized in Java 21, allowing type checks and null handling directly in branches. These are standard capabilities available in Java 27 without enabling preview features.

## 2. Selector types and case labels

For traditional constant-label switches, the selector is typically one of these types:

- Primitive types **byte**, **short**, **char**, or **int**.
- Corresponding wrapper types **Byte**, **Short**, **Character**, or **Integer**.
- **String**.
- An **enum** type.

The types **long**, **float**, **double**, and **boolean** cannot be used with traditional constant switches. Java now also provides switches using pattern matching for broader reference types; a later section covers this usage.

Traditional **case** labels must be valid compile-time constants, such as integer literals, character literals, string literals, or enum constant names. Ordinary variables cannot be used as case labels. Labels within the same switch must not be duplicated.

Example with integers:

~~~java
int priority = 2;

switch (priority) {
    case 1:
        System.out.println("Critical");
        break;
    case 2:
        System.out.println("High");
        break;
    case 3:
        System.out.println("Normal");
        break;
    default:
        System.out.println("Unknown");
}
~~~

With **String**, matching is case-sensitive. The label **"start"** does not match **"START"**. With enums, write the constant name without the enum type prefix:

~~~java
enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}

OrderStatus status = OrderStatus.PAID;

switch (status) {
    case NEW:
        System.out.println("New order");
        break;
    case PAID:
        System.out.println("Paid");
        break;
    case SHIPPED:
        System.out.println("Shipping");
        break;
    case CANCELLED:
        System.out.println("Cancelled");
        break;
}
~~~

## 3. Switch statement with colon labels

The traditional syntax uses a colon after the **case** label:

~~~java
switch (statusCode) {
    case 200:
        System.out.println("Success");
        break;
    case 400:
    case 422:
        System.out.println("Invalid request");
        break;
    case 401:
        System.out.println("Unauthorized");
        break;
    default:
        System.out.println("Other response");
}
~~~

After finding a matching label, the program begins executing from that point and continues through subsequent statements until it encounters **break**, **return**, **throw**, or the end of the switch construct. Without **break**, control flow can pass into subsequent branches. This behavior is called *fall-through*.

In the example above, both labels **400** and **422** lead to the same processing block. This is intentional fall-through because there are no statements between the two labels. If you forget **break** after a branch that has statements, the program may inadvertently execute the next branch as well.

A switch statement is not required to handle every selector value. If no label matches and there is no **default**, the switch ends without executing any branch. This can be appropriate when ignoring certain cases is intentional; for business data, there should usually be an explicit branch handling unexpected values.

## 4. Switch statement with arrow rules

Java supports arrow-form labels **->**. Each branch can contain an expression statement, a block of statements, or a throw statement. Arrow branches do not automatically fall through to the next branch, so there is no need to write **break** to prevent fall-through.

~~~java
switch (statusCode) {
    case 200 -> System.out.println("Success");
    case 400, 422 -> System.out.println("Invalid request");
    case 401 -> System.out.println("Unauthorized");
    default -> System.out.println("Other response");
}
~~~

Multiple labels can be grouped into a single branch using commas. This style clarifies values that share the same behavior:

~~~java
switch (command) {
    case "start", "restart" -> startService();
    case "stop" -> stopService();
    case "status" -> printStatus();
    default -> printUsage();
}
~~~

If a branch needs multiple statements, use a block:

~~~java
switch (status) {
    case NEW -> {
        validateOrder();
        reserveInventory();
        saveOrder();
    }
    case PAID -> {
        createShipment();
        notifyCustomer();
    }
    case CANCELLED -> cancelPendingWork();
}
~~~

Inside a switch statement block, you can use **break** to exit the switch early, **return** to return from the enclosing method, or **throw** to throw an exception. Arrow rules automatically prevent execution from continuing into another branch once the branch completes normally.

## 5. Switch expression producing a value

A switch expression is used when the outcome of branch selection needs to become a value. Instead of declaring a variable and assigning to it in each branch, you can write directly:

~~~java
String label = switch (status) {
    case NEW -> "Newly created";
    case PAID -> "Paid";
    case SHIPPED -> "Shipping";
    case CANCELLED -> "Cancelled";
};
~~~

A switch expression must produce a value on every normal execution path within the value domain for which the compiler checks exhaustiveness. With an enum, the compiler can confirm exhaustiveness when all enum constants are listed. If the selector belongs to a broader value domain, **default** can be used to handle the remainder. A **null** value still needs to be handled explicitly with **case null** or checked beforehand; **default** does not match null automatically.

Example classifying result codes:

~~~java
String category = switch (statusCode) {
    case 200, 201, 204 -> "success";
    case 400, 401, 403, 404, 422 -> "client-error";
    case 500, 502, 503, 504 -> "server-error";
    default -> "other";
};
~~~

The result of a switch expression can be returned directly:

~~~java
static String describe(OrderStatus status) {
    return switch (status) {
        case NEW -> "Order is awaiting processing";
        case PAID -> "Order has been paid";
        case SHIPPED -> "Order has been shipped";
        case CANCELLED -> "Order has been cancelled";
    };
}
~~~

A switch expression can also be used in assignments, **return** statements, method call arguments, or larger expressions. Prefer an expression when each branch only needs to compute a result; this style determines the value in one place and reduces bugs from forgetting an assignment.

## 6. Using blocks and yield in switch expressions

When a branch needs to declare local variables or perform multiple steps before producing a result, use a block and **yield**:

~~~java
int shippingFee = switch (region) {
    case "INNER_CITY" -> 20_000;
    case "SUBURB" -> 35_000;
    case "REMOTE" -> {
        int baseFee = 50_000;
        int surcharge = calculateRemoteSurcharge();
        yield baseFee + surcharge;
    }
    default -> throw new IllegalArgumentException(
        "Unsupported region: " + region
    );
};
~~~

**yield** ends the current branch and supplies the value to the switch expression. It differs from **return**, because **return** exits the enclosing method. It also differs from **break**, which is used to exit a control construct such as a switch statement or loop.

Inside a switch expression block, every normal execution path must produce a value via **yield**; an execution path can also complete abruptly with a statement such as **throw** or **return**. The following example is invalid because the block branch has a path that reaches the end of the block without producing a value:

~~~java
// Invalid: block does not yield a value on every path
int result = switch (mode) {
    case "A" -> {
        if (enabled) {
            yield 1;
        }
    }
    default -> 0;
};
~~~

This can be fixed by providing a result for every branch of the condition:

~~~java
int result = switch (mode) {
    case "A" -> {
        if (enabled) {
            yield 1;
        } else {
            yield 0;
        }
    }
    default -> 0;
};
~~~

When a branch has only a simple calculation, there is no need to create a block or use **yield**; a direct arrow expression is more readable.

## 7. Exhaustiveness and default

*Exhaustiveness* is an important requirement of switch expressions. The compiler must be able to verify that every possible value entering the expression leads to a branch that produces a result or throws an exception.

With an enum, all constants can be listed:

~~~java
enum PaymentState {
    PENDING, APPROVED, REJECTED
}

PaymentState paymentState = PaymentState.PENDING;

String message = switch (paymentState) {
    case PENDING -> "Pending";
    case APPROVED -> "Approved";
    case REJECTED -> "Rejected";
};
~~~

If a new enum constant is added, switch code lacking a corresponding branch may fail to compile upon recompilation. This is the benefit of exhaustively listing the states an application must handle.

When the selector comes from an open domain or may receive new values unknown to the source code in advance, **default** handles the remainder:

~~~java
String description = switch (externalCode) {
    case "A1" -> "Accepted";
    case "R1" -> "Rejected";
    default -> "Unrecognized code";
};
~~~

There is a design decision to weigh with enums. If you want the compiler to remind you when the enum is extended, list each constant and do not add **default** mechanically. If data can arrive from an external system, a different version, or an uncontrolled source, include an appropriate fallback branch. **default** makes a switch expression exhaustive, but it can prevent the code from clearly flagging when a new enum value is added.

## 8. Handling null in modern switch

With a traditional constant switch on reference types like **String** or enum, a **null** selector causes a **NullPointerException**. The **default** label does not automatically match null.

Since Java 21, switch with pattern matching has been standardized and supports the **case null** label. Missing data can be handled explicitly:

~~~java
String message = switch (command) {
    case null -> "No command provided";
    case "start" -> "Starting";
    case "stop" -> "Stopping";
    default -> "Unsupported command";
};
~~~

This syntax also works in a switch statement:

~~~java
switch (command) {
    case null -> System.err.println("Command is required");
    case "start" -> startService();
    case "stop" -> stopService();
    default -> System.err.println("Unknown command");
}
~~~

The **case null** label turns the switch into a pattern switch. Do not assume **default** replaces a null branch; if null is a valid input that needs handling, declare it explicitly. If null violates the contract, you can check early with **Objects.requireNonNull** or return an appropriate validation error.

## 9. Combining switch with pattern matching

Pattern matching in switch allows selecting a branch by an object's type and binding a pattern variable for immediate use inside the branch. This feature has been a standard Java language feature since Java 21.

~~~java
static String describe(Object value) {
    return switch (value) {
        case null -> "No value";
        case String text when !text.isBlank() -> "Text: " + text;
        case String text -> "Blank text";
        case Integer number -> "Integer: " + number;
        default -> "Other data type";
    };
}
~~~

In the example, **String text** checks whether the object is of type String and creates a pattern variable **text** usable in the branch. The **when** guard adds a condition to the pattern; if the string is not blank, the first branch is chosen, while an empty/blank string proceeds to the next String branch. **default** handles unlisted types.

Branch order matters. Placing a general pattern first can prevent specific patterns behind it from ever being selected; the compiler detects shadowed cases (*dominated labels*). Place specific branches before general branches and use guards only when the condition is genuinely needed.

Pattern switch is useful when the data model consists of multiple types, such as a sealed hierarchy or results from different message types. For simple choices among a few constants, a traditional switch or constant switch expression is often easier to read.

## 10. Comparing switch statement and switch expression

| Criterion | Switch statement | Switch expression |
|---|---|---|
| Purpose | Execute statement branches | Select and produce a value |
| Usage | Standalone statement | In assignment, return, or expression |
| Exhaustiveness | May omit branches for some values | Must produce a result for every case |
| Arrow rule | Supported, no fall-through | Supported, each branch produces a value or completes abruptly |
| Multi-statement block | Executes statements in the block | Uses yield to supply the value |
| Default | Depends on business requirements | Required when exhaustiveness is not otherwise proven |
| Branch exit | Can use break, return, throw | Uses expression value, yield, or throw |

An example solving the same problem both ways:

~~~java
// Switch statement
String statementLabel;
switch (status) {
    case NEW -> statementLabel = "New";
    case PAID -> statementLabel = "Paid";
    case SHIPPED -> statementLabel = "Shipping";
    case CANCELLED -> statementLabel = "Cancelled";
    default -> statementLabel = "Unknown";
}

// Switch expression
String expressionLabel = switch (status) {
    case NEW -> "New";
    case PAID -> "Paid";
    case SHIPPED -> "Shipping";
    case CANCELLED -> "Cancelled";
};
~~~

In the first example, the variable must be declared beforehand and assigned in each branch. In the second example, the entire value is computed directly at the declaration site. When the goal is simply computing a value from multiple cases, a switch expression is usually more concise and easier to verify.

## 11. Choosing the right construct and common mistakes

Use a switch statement when each branch mainly performs actions: calling services, logging, updating state, or orchestrating work. Use a switch expression when each branch produces a value: display labels, fee tiers, policies, classification results, or domain objects.

Some common mistakes:

| Symptom | Cause | Fix |
|---|---|---|
| A branch executes into the next branch | Using colon labels and missing break | Use arrow rules or add break if truly needed |
| Switch expression reports non-exhaustive | Missing case, default, or throwing branch | Cover the full value domain or add a fallback branch |
| NullPointerException occurs | Selector is null in a switch that does not handle null | Validate input or use case null in a pattern switch |
| Fails to compile when adding a new enum constant | Switch expression lists all enums and has not added the new constant | Add a branch for the new state and verify business logic |
| Later branch is unreachable | General pattern precedes a specific pattern | Order specific patterns before general patterns |
| Block expression fails to produce a value | A path in the block neither yields nor throws | Ensure every path yields or completes abruptly |
| String fails to match despite looking identical | String switch is case-sensitive or whitespace differs | Normalize input per business rules before switching |

Do not add **default** just to silence the compiler when handling an internal enum with a closed value domain. Conversely, when reading codes from external systems, include a fallback branch to avoid missing new or invalid values. This choice should depend on control over the data domain and how the application intends to detect changes.

## 12. Switch usage checklist

- [ ] Choose a switch statement when performing actions and a switch expression when producing a value.
- [ ] Prefer arrow rules to avoid unintended fall-through.
- [ ] If using colon labels, clearly identify where each branch terminates.
- [ ] List all enum constants exhaustively when you want the compiler to detect new states.
- [ ] Use default for open data domains or inputs outside your control.
- [ ] Handle null explicitly when null is a supported case.
- [ ] In a switch expression, every branch must produce a value or throw an exception.
- [ ] Use yield for blocks requiring multi-step computation in a switch expression.
- [ ] Order specific patterns before general patterns and avoid dominated branches.
- [ ] Test boundary values, invalid values, null, and newly added states.

Modern switch provides a clear way to express both action dispatch and value computation. Choosing the right switch form, declaring a complete value domain, and handling null intentionally make control-flow code easier to read, easier to test, and safer as the business model evolves.
