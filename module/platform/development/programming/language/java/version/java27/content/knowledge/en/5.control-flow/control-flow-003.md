# Break, continue, and loop termination conditions

In Java 27, loops allow executing a block of statements multiple times. The loop condition determines when repetition continues or stops; the two statements **break** and **continue** allow altering execution flow directly inside the loop body.

- **break** terminates the nearest matching loop or **switch** statement.
- **continue** skips the remainder of the current iteration and proceeds to the next check or iteration.
- **break** and **continue** can be paired with a label to control a labeled statement, typically an outer loop in a nested structure.

This article presents how to use these statements with **for**, **while**, **do-while**, enhanced **for**, and **switch**, and explains how to design termination conditions to avoid unintended infinite loops.

## 1. How do loops terminate?

A typical loop continues while the loop condition remains true and terminates when the condition becomes false. Java has four commonly used loop forms:

| Loop type | When the condition is checked | How many times the body can run |
|---|---|---|
| **while** | Before each run of the loop body | Can be 0 times |
| **do-while** | After each run of the loop body | At least 1 time |
| **for** | Before each run of the loop body | Can be 0 times |
| Enhanced **for** | Per element of an array or **Iterable** object | 0 times if there are no elements |

### while

The **while** loop checks the condition before running the loop body. If the initial condition is **false**, the loop body runs zero times.

~~~java
int count = 0;

while (count < 3) {
    System.out.println(count);
    count++;
}
~~~

Output:

~~~text
0
1
2
~~~

Each iteration, **count** increases by 1. When **count** reaches 3, the condition **count < 3** is false and the loop terminates.

### do-while

The **do-while** loop executes the loop body first and then checks the condition. Therefore, the loop body always runs at least once.

~~~java
int count = 0;

do {
    System.out.println(count);
    count++;
} while (count < 3);
~~~

Syntax detail to remember: the **do-while** statement ends with a semicolon after the condition expression.

### for

The traditional **for** loop consists of three parts: initialization, condition, and update:

~~~java
for (int index = 0; index < 3; index++) {
    System.out.println(index);
}
~~~

Execution order:

1. The initialization part runs once before the loop.
2. The condition is checked.
3. If the condition is true, the loop body runs.
4. The update part runs after the loop body.
5. Control returns to checking the condition.

If the condition is false from the start, the loop body does not run. The initialization and update parts can contain multiple expressions, though keeping code simple makes the execution order easier to understand.

### Enhanced for

Enhanced **for** iterates sequentially over elements of an array or an object implementing **Iterable**:

~~~java
String[] languages = {"Java", "Kotlin", "Scala"};

for (String language : languages) {
    System.out.println(language);
}
~~~

The loop ends naturally once all elements have been traversed. Use **break** to stop early or **continue** to skip the remainder of processing for the current element.

## 2. break: terminating a loop or switch

An unlabeled **break** statement terminates the nearest enclosing **switch** statement or loop. Program execution resumes at the statement immediately following the terminated construct.

### break in a loop

Example finding the first element that satisfies a condition:

~~~java
int[] numbers = {4, 8, 15, 16, 23, 42};
int target = 15;
int found = -1;

for (int number : numbers) {
    if (number == target) {
        found = number;
        break;
    }
}

System.out.println(found);
~~~

When **15** is found, the **break** statement terminates the loop. The remaining elements are not visited. If no matching element exists, the loop finishes naturally and **found** keeps the value **-1**.

Use **break** when you already have a sufficient result or do not need to perform the remaining iterations, for example:

- Found the target element.
- Reached the retry limit.
- Detected a condition making subsequent steps unnecessary.
- Read an end-of-stream marker in a data stream.

### break in a switch statement

In a **switch** form using **case** labels and colons, **break** is typically used to end the current branch and exit the **switch** statement:

~~~java
int statusCode = 404;

switch (statusCode) {
    case 200:
        System.out.println("Success");
        break;
    case 404:
        System.out.println("Not found");
        break;
    default:
        System.out.println("Other status");
}
~~~

If **break** is omitted in this form of switch, execution can continue into the next **case** label (fall-through), except in cases disallowed by Java's rules. This can be intentional behavior, but it is often a source of bugs when the author forgets **break**.

Java now also supports switch using arrow labels:

~~~java
switch (statusCode) {
    case 200 -> System.out.println("Success");
    case 404 -> System.out.println("Not found");
    default -> System.out.println("Other status");
}
~~~

Each arrow-form switch rule executes only its matching branch and does not automatically fall through to the next branch; therefore, you do not need to add **break** merely to prevent running across branches.

For a switch expression used to produce a value, use **yield** inside a branch block when you need to return the branch's value:

~~~java
String description = switch (statusCode) {
    case 200 -> "Success";
    case 404 -> "Not found";
    default -> {
        String message = "HTTP status " + statusCode;
        yield message;
    }
};
~~~

**yield** provides the result for a switch expression. It is not a general replacement for **break** in loops or switch statements.

When a **switch** is nested inside a loop, distinguish the targets of the two statements:

- An unlabeled **break** exits the nearest **switch**; the enclosing loop continues.
- An unlabeled **continue** finds the nearest enclosing loop, because **switch** is not a loop. Therefore, **continue** inside a switch branch can advance to the next iteration of the loop containing the switch.

~~~java
int[] values = {0, 1, 2};

for (int value : values) {
    switch (value) {
        case 0:
            System.out.println("Switch finished for zero");
            break;
        case 1:
            System.out.println("Skip the rest for one");
            continue;
        default:
            System.out.println("Process " + value);
    }

    System.out.println("After switch: " + value);
}
~~~

In this example, **break** in the switch statement branch exits the switch for **value** equal to 0 and then runs the **After switch** statement. **continue** in the switch branch for **value** equal to 1 jumps to the next element of the loop, so the **After switch** statement is skipped on that iteration.

## 3. continue: skipping the remainder of an iteration

The **continue** statement skips the remaining statements in the current loop body and proceeds to the next step of that loop. It does not terminate the entire loop.

### continue in while

~~~java
int number = 0;

while (number < 6) {
    number++;

    if (number % 2 == 0) {
        continue;
    }

    System.out.println(number);
}
~~~

Output:

~~~text
1
3
5
~~~

When **number** is even, **continue** skips the print statement. Execution returns to checking the **while** condition.

With **while**, you must update the control variable before a **continue** statement if that update is necessary for the loop to progress toward its termination condition. If the update is placed after **continue**, the iteration may never advance.

Logically incorrect example:

~~~java
int number = 0;

while (number < 5) {
    if (number == 2) {
        continue;
    }

    number++;
}
~~~

When **number** equals 2, the program repeatedly returns to the top of the loop without incrementing **number**. The condition **number < 5** remains true and the loop never terminates.

This can be fixed by updating before checking:

~~~java
int number = 0;

while (number < 5) {
    number++;

    if (number == 2) {
        continue;
    }

    System.out.println(number);
}
~~~

### continue in for

In a traditional **for** loop, **continue** jumps to the update part before checking the next condition:

~~~java
for (int number = 0; number < 6; number++) {
    if (number % 2 == 0) {
        continue;
    }

    System.out.println(number);
}
~~~

Output:

~~~text
1
3
5
~~~

In this example, when **continue** executes, the expression **number++** still runs. This is an important difference compared to the **while** example: the update part of **for** lives in the loop's control header.

### continue in do-while

With **do-while**, **continue** jumps to the condition check at the end of the loop:

~~~java
int number = 0;

do {
    number++;

    if (number % 2 == 0) {
        continue;
    }

    System.out.println(number);
} while (number < 5);
~~~

Even when **continue** is hit, the condition **number < 5** is still checked. If the control variable is not updated before **continue**, verify whether the condition can become false to avoid an infinite loop.

### continue in enhanced for

In enhanced **for**, **continue** skips the remainder of processing for the current element and moves to the next element:

~~~java
String[] names = {"An", "", "Binh", "Chi"};

for (String name : names) {
    if (name.isBlank()) {
        continue;
    }

    System.out.println(name);
}
~~~

Output:

~~~text
An
Binh
Chi
~~~

## 4. break and continue in nested loops

When one loop is inside another loop, unlabeled **break** and **continue** only affect the nearest enclosing loop.

### Unlabeled break only exits the innermost loop

~~~java
for (int row = 1; row <= 3; row++) {
    for (int column = 1; column <= 3; column++) {
        if (column == 2) {
            break;
        }

        System.out.println(row + ":" + column);
    }
}
~~~

Output:

~~~text
1:1
2:1
3:1
~~~

Each time **column** reaches 2, the inner loop terminates. The outer loop continues with the next value of **row**.

### Unlabeled continue only continues the innermost loop

~~~java
for (int row = 1; row <= 2; row++) {
    for (int column = 1; column <= 3; column++) {
        if (column == 2) {
            continue;
        }

        System.out.println(row + ":" + column);
    }
}
~~~

Output:

~~~text
1:1
1:3
2:1
2:3
~~~

Here, **continue** skips the rest of the iteration where **column** equals 2, and the inner loop proceeds to the next column. The outer loop continues running normally.

## 5. Labels and labeled break

A label is a name placed before a statement and terminated by a colon. In nested structures, labels allow specifying which statement to exit.

### break label to exit an outer loop

~~~java
search:
for (int row = 0; row < 3; row++) {
    for (int column = 0; column < 3; column++) {
        if (row == 1 && column == 2) {
            break search;
        }

        System.out.println(row + ":" + column);
    }
}

System.out.println("Search finished");
~~~

When the search condition is true, **break search** terminates the loop labeled **search**, meaning the entire outer loop construct. Execution continues at the statement after that loop.

A **break label** statement can exit any enclosing labeled statement, including a plain block:

~~~java
String input = "Java";

validation: {
    if (input == null) {
        break validation;
    }

    if (input.isBlank()) {
        break validation;
    }

    System.out.println("Input is valid");
}

System.out.println("Validation finished");
~~~

In this example, the label **validation** is attached to a block. **break validation** exits that block. Thus, a **break** label does not have to be attached to a loop; it must identify an enclosing labeled statement at the site of the **break**.

Do not view labels as an arbitrary **goto**. **break label** only transfers control out of the labeled statement according to Java's rules; it cannot jump into a block or to an arbitrary location in a method.

## 6. Labeled continue to continue an outer loop

**continue label** advances to the next iteration of the labeled loop. The target label of **continue** must be attached to a loop statement such as **for**, **while**, **do-while**, or enhanced **for**.

Example: traversing a matrix and skipping the rest of the current row when encountering an invalid value:

~~~java
int[][] matrix = {
    {1, 2, 3},
    {4, -1, 6},
    {7, 8, 9}
};

rows:
for (int row = 0; row < matrix.length; row++) {
    for (int column = 0; column < matrix[row].length; column++) {
        if (matrix[row][column] < 0) {
            continue rows;
        }

        System.out.println(matrix[row][column]);
    }
}
~~~

Output:

~~~text
1
2
3
7
8
9
~~~

When **-1** is encountered, **continue rows** ends the remainder of the current row iteration and moves to the next step of the **rows** loop. For a labeled **for** loop, the outer loop's update part is executed before checking the condition of the next iteration.

One important point: the label must be placed directly before the loop you want to continue. If the label is attached to a block enclosing the loop, **continue** cannot target that block label.

~~~java
outerBlock: {
    // continue outerBlock; // Invalid: outerBlock is not attached to a loop
    for (int i = 0; i < 3; i++) {
        System.out.println(i);
    }
}
~~~

Normally, labels should only be used when explicit control over a nested loop is needed. If the intent can be expressed by extracting a method or using an appropriate data structure, the code is often easier to read.

## 7. Distinguishing break, continue, return, and loop conditions

Different ways of ending execution flow have different scopes of effect:

| Statement or situation | Effect |
|---|---|
| Loop condition becomes **false** | Terminates the current loop naturally |
| **break** | Exits the nearest loop or switch |
| **break label** | Exits the enclosing labeled statement |
| **continue** | Skips the remainder of the current iteration and moves to the next step of the nearest loop |
| **continue label** | Advances to the next iteration of the labeled loop |
| **return** | Terminates the current method; if inside a loop body, the loop terminates as well |
| **throw** | Transfers control to a matching exception handler; if unhandled in the current method, the method completes abruptly |

Example showing **return** ends the entire method, not just the loop:

~~~java
int findFirstPositive(int[] values) {
    for (int value : values) {
        if (value > 0) {
            return value;
        }
    }

    return -1;
}
~~~

When the first positive number is found, **return** returns the result and exits the method immediately. There is no need to add **break** after **return** because any statement after it will not execute.

If you only want to stop the loop while still needing to run statements after the loop, use **break**:

~~~java
boolean found = false;

for (int value : values) {
    if (value > 0) {
        found = true;
        break;
    }
}

System.out.println("Found: " + found);
~~~

## 8. Designing loop termination conditions

A loop can terminate naturally when the condition is no longer true, or terminate early with **break**. For a loop to work correctly, clearly identify the continuation condition, the control variable, and how execution progresses toward the termination state.

### Ensure the control variable makes progress

For counter-based loops, update the counter in the direction that makes the condition eventually become false:

~~~java
for (int attempt = 1; attempt <= 3; attempt++) {
    System.out.println("Attempt " + attempt);
}
~~~

With **while**, update the control variable yourself inside the loop body:

~~~java
int remaining = 3;

while (remaining > 0) {
    System.out.println("Remaining: " + remaining);
    remaining--;
}
~~~

If the control variable does not change, or changes in a direction that keeps the condition true, the loop may run indefinitely.

### Use break for early termination conditions

You can use **while (true)** when the termination point depends on an event occurring inside the loop body:

~~~java
int[] values = {3, 6, 9, 12};

int index = 0;
int total = 0;

while (true) {
    if (index == values.length) {
        break;
    }

    total += values[index];
    index++;
}

System.out.println(total);
~~~

The loop terminates when **index** equals the array length. However, for this simple example, a **for** or enhanced **for** loop is usually more concise and carries less risk of missing an update:

~~~java
int total = 0;

for (int value : values) {
    total += value;
}

System.out.println(total);
~~~

Choose **while (true)** when the termination condition is awkward to express at the top of the loop, such as an event loop or reading input until an end marker is received. When using this pattern, ensure every valid execution path can reach an exit point.

### Use sentinel values

A sentinel is an agreed-upon value or signal indicating the end of data. For example, processing a sequence of numbers and stopping upon encountering a negative value:

~~~java
int[] inputs = {10, 20, 30, -1, 40};
int total = 0;

for (int input : inputs) {
    if (input < 0) {
        break;
    }

    total += input;
}

System.out.println(total); // 60
~~~

The sentinel value must be chosen so it cannot be confused with valid data under the problem's rules. If the data has no suitable sentinel value, you can use a separate state representation, such as **Optional**, a read result, or a termination flag.

### Use continue to filter elements

When you want to skip certain elements while still processing the remaining ones, **continue** can clarify intent:

~~~java
int[] scores = {8, -1, 9, 0, 10};
int total = 0;
int validCount = 0;

for (int score : scores) {
    if (score < 0) {
        continue;
    }

    total += score;
    validCount++;
}

if (validCount > 0) {
    System.out.println((double) total / validCount);
}
~~~

Negative scores are skipped; remaining elements are summed and counted. Checking **validCount > 0** avoids division by zero when there is no valid data.

## 9. Common mistakes when using break and continue

| Symptom | Cause | Fix |
|---|---|---|
| **break** only exits the innermost loop | Unlabeled **break** always selects the nearest loop or switch | Use **break label** if you genuinely need to exit an outer construct |
| **continue** only skips the inner loop's iteration | Unlabeled **continue** targets the nearest loop | Use **continue label** if you need to move to the outer loop's next iteration |
| Loop runs infinitely after **continue** | The control variable in **while** or **do-while** is not updated before re-checking | Move the update before the **continue** branch or redesign the condition |
| Colon-style switch falls through to the next branch | Missing **break** when fall-through is unintended | Add **break** or use arrow-form switch rules where appropriate |
| **continue label** does not compile | Target label is not attached to an enclosing loop statement | Attach the label directly to the loop to continue |
| Using **break** after **return** | **return** already terminates the method | Remove the unreachable statement |
| Loop exits before processing all required data | Termination condition or **break** placement is too broad | Re-check the condition and branch flow |

### Practical guidelines

- Prefer loop conditions that clearly express when to continue.
- Use **break** when a result has been found or processing the remainder is unnecessary.
- Use **continue** when you want to skip one processing pass and proceed to the next element or iteration.
- With nested loops, only use labels when they clarify the control target; avoid generic label names or overuse.
- Ensure no **continue** branch in **while** or **do-while** skips a required state update.
- Test cases with empty data, no matching elements, and termination occurring on the very first iteration.
- If loop exit logic becomes hard to read, consider extracting the processing into a method with a clear return value.

## 10. Complete example: searching in a matrix

The following example searches for a value in a matrix. When found, the program exits both loops using **break label**; negative values are skipped using **continue**:

~~~java
int[][] matrix = {
    {2, 4, 6},
    {8, -1, 10},
    {12, 14, 16}
};

int target = 10;
int foundRow = -1;
int foundColumn = -1;

search:
for (int row = 0; row < matrix.length; row++) {
    for (int column = 0; column < matrix[row].length; column++) {
        int value = matrix[row][column];

        if (value < 0) {
            continue;
        }

        if (value == target) {
            foundRow = row;
            foundColumn = column;
            break search;
        }
    }
}

if (foundRow >= 0) {
    System.out.println(
        "Found at row " + foundRow + ", column " + foundColumn
    );
} else {
    System.out.println("Not found");
}
~~~

Output:

~~~text
Found at row 1, column 2
~~~

In the example:

- The two **for** loops iterate row by row and column by column.
- **continue** skips negative values and continues checking the next column.
- When the target value is found, the program saves the coordinates and uses **break search** to exit the outermost loop.
- After the loop, the program checks the search result and prints the corresponding message.

When using **break**, **continue**, and termination conditions, always identify which statement is the control-flow target, which variable determines the next iteration, and which case guarantees the loop stops. Mastering these rules helps Java 27 programs handle loops accurately, avoid missing data, and prevent infinite-loop bugs.
