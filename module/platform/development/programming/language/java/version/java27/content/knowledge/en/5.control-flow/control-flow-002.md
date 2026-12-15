# Loops: for, while, do-while, and enhanced for

Loops allow a program to execute a group of statements multiple times. Instead of rewriting the same operation for each iteration or each element, you describe the continuation condition and the work to repeat. Java 27 provides the **for**, **while**, **do-while**, and **enhanced for** loop forms.

These are all standard Java syntax and do not require enabling preview features. Each form fits a specific situation: iterating by count or index, looping until state changes, executing at least once, or iterating sequentially over elements of an array or an **Iterable** object.

The code snippets in this lesson are method bodies, except for the complete example that includes a full **main** declaration. If you place them inside a regular class, add imports for the **java.util** types used, such as **List**, **Map**, **Iterator**, **ArrayList**, and **Arrays**. In a Java 27 compact source file, public types exported by the **java.base** module are imported implicitly.

## 1. General structure of a loop

A loop typically has three parts:

1. **Initialization** of initial state, such as a counter variable.
2. **Condition** deciding whether to execute the next iteration.
3. **Update** of state to progress toward the termination point.

The loop body contains the work performed on each iteration. If the state does not change in a way that makes the condition **false**, the loop may run forever.

For example, printing the numbers from 1 to 5:

~~~java
for (int number = 1; number <= 5; number++) {
    System.out.println(number);
}
~~~

Output:

~~~text
1
2
3
4
5
~~~

A loop can execute zero times, one time, or many times. The differences between loop types lie in where the condition is checked, how updates happen, and how the next element is obtained.

## 2. Basic for loop

Use the basic **for** loop when you know how to count iterations, need an index to access elements, or want to place initialization, condition, and update in one spot.

### 2.1. Syntax and execution order

Syntax:

~~~java
for (initialization; condition; update) {
    // loop body
}
~~~

The condition expression of conditional loops must have type **boolean** or **Boolean**. If **Boolean** is used and its value is **null**, converting it to **boolean** causes a **NullPointerException**; normally, a primitive boolean expression should be used.

The three parts inside the parentheses have distinct roles:

| Part | When executed | Purpose |
|---|---|---|
| Initialization | Once before the first iteration | Declare or assign initial values |
| Condition | Before each iteration | If **true**, run the body; if **false**, terminate |
| Update | After the body finishes normally or hits **continue** targeting this **for** loop | Increment, decrement, or update state |

Execution order:

~~~mermaid
flowchart TD
    A["Initialization"] --> B["Evaluate condition"]
    B -->|true| C["Execute loop body"]
    C --> D["Update"]
    D --> B
    B -->|false| E["Exit loop"]
~~~

Example counting from 0 to 4:

~~~java
for (int i = 0; i < 5; i++) {
    System.out.println("Iteration " + i);
}
~~~

Here, **int i = 0** runs once at the start; **i < 5** is checked before each iteration; **i++** runs after the body to increment the counter by 1. When **i** equals 5, the condition is false and the loop ends.

The condition is checked before running the body, so if the condition is false from the start, the loop body is not executed:

~~~java
for (int i = 10; i < 5; i++) {
    System.out.println(i); // Not executed
}
~~~

### 2.2. Counting down and changing step size

The update part does not have to use **i++**. You can count backward or increment by an appropriate step:

~~~java
for (int i = 5; i >= 1; i--) {
    System.out.println(i);
}
~~~

~~~java
for (int i = 0; i <= 10; i += 2) {
    System.out.println(i);
}
~~~

The first example prints from 5 down to 1. The second prints only even numbers from 0 to 10. Choose consistent conditions and update steps to avoid skipping or repeating values.

### 2.3. Parts of for can be omitted

The initialization, condition, and update parts can all be left blank, but the two separating semicolons must be kept:

~~~java
int i = 0;

for (; i < 3;) {
    System.out.println(i);
    i++;
}
~~~

This example is equivalent to a normal counting loop. Unless there is a special reason, place the update in the loop header so readers can follow it easily.

If the condition is omitted, Java treats the condition as always true:

~~~java
for (;;) {
    // Perform work until an exit statement is reached
}
~~~

This is an intentional infinite loop. There must be a clear exit path, typically a **break** statement when a termination condition is met.

### 2.4. Scope of the counter variable

If the counter variable is only used inside the loop, declare it directly in the initialization part:

~~~java
for (int index = 0; index < 3; index++) {
    System.out.println(index);
}

// index is no longer in scope here
~~~

The variable **index** is scoped only to the **for** statement and its loop body. This declaration style prevents accidentally using or modifying the counter variable elsewhere.

If you need the value after the loop, declare the variable before the loop:

~~~java
int index;

for (index = 0; index < 3; index++) {
    System.out.println(index);
}

System.out.println("Value after loop: " + index);
~~~

### 2.5. Multiple initialization or update expressions

A **for** loop can initialize and update multiple expressions, separated by commas:

~~~java
for (int left = 0, right = 4; left < right; left++, right--) {
    System.out.println(left + " - " + right);
}
~~~

This is useful when two variables move toward each other or need to be updated in parallel. Variables declared within the same variable declaration must have the same explicit type. Do not pack multiple variables into one loop if doing so makes the processing flow hard to read.

## 3. While loop

Use **while** when the number of iterations is not known in advance and continuation depends on a condition or state that changes inside the loop body.

Syntax:

~~~java
while (condition) {
    // loop body
}
~~~

Java evaluates the condition before each iteration. When the condition is **true**, the loop body executes; when it is **false**, the program exits the loop. Because the condition is checked beforehand, the loop body may execute zero times.

Example counting until a variable reaches 5:

~~~java
int count = 1;

while (count <= 5) {
    System.out.println(count);
    count++;
}
~~~

The output is the numbers 1 through 5. The variable **count** is incremented in the loop body; if you forget to update this variable, the condition remains true and the program may loop infinitely.

### 3.1. Looping when the iteration count is unknown

Example reading input until the user enters a stop command:

~~~java
String command = IO.readln("Enter command (exit to stop): ");

while (command != null && !command.equalsIgnoreCase("exit")) {
    IO.println("You entered: " + command);
    command = IO.readln("Enter command (exit to stop): ");
}

IO.println("Finished.");
~~~

In this example, the number of iterations depends on user input. The condition also checks for end-of-input (**null**) to avoid calling a method on a null reference.

**IO.readln** is a line-oriented input/output API available in Java 27. In programs using another input API, the principle of **while** remains the same: update the data being inspected before the next condition evaluation.

### 3.2. Infinite while loop

You can write a continuously running loop using a condition that is always true:

~~~java
while (true) {
    String command = IO.readln("Enter exit to finish: ");

    if (command == null || command.equalsIgnoreCase("exit")) {
        break;
    }

    IO.println("Processing: " + command);
}
~~~

The loop only terminates when the **break** statement is executed. This is a common structure in command-processing loops or simple interactive programs.

## 4. Do-while loop

Use **do-while** when the loop body needs to run at least once before checking the condition. Unlike **while**, the condition is placed at the end.

Syntax:

~~~java
do {
    // loop body
} while (condition);
~~~

Notice the semicolon after **while (condition);**. This semicolon is a required part of the syntax.

Example:

~~~java
int count = 1;

do {
    System.out.println(count);
    count++;
} while (count <= 5);
~~~

The output is the numbers 1 through 5.

Even when the condition is false from the beginning, the **do-while** body is still executed once:

~~~java
int value = 10;

do {
    System.out.println("Value: " + value);
} while (value < 5);
~~~

The program still prints **Value: 10**, then checks the condition and terminates.

### 4.1. Use cases: menus or input confirmation

A menu that needs to be displayed at least once often fits **do-while**:

~~~java
int choice;

do {
    IO.println("1. View info");
    IO.println("2. Update info");
    IO.println("0. Exit");

    String input = IO.readln("Select an option: ");

    if (input == null) {
        choice = 0;
    } else {
        try {
            choice = Integer.parseInt(input);
        } catch (NumberFormatException exception) {
            choice = -1;
        }
    }

    switch (choice) {
        case 1 -> IO.println("Viewing info...");
        case 2 -> IO.println("Updating info...");
        case 0 -> IO.println("Goodbye.");
        default -> IO.println("Invalid choice.");
    }
} while (choice != 0);
~~~

The menu is displayed before the program checks whether the choice requests exit. If the user enters invalid input, the program displays a message and returns to the menu.

**do-while** is also suitable when you need to prompt the user to re-enter data at least once. If it can be determined upfront that no work is needed, **while** is usually more appropriate.

## 5. Enhanced for loop

**Enhanced for**, also known as the *for-each loop*, iterates sequentially over each element in an array or an object implementing **Iterable**. This form makes code easier to read when you only need to process each element and do not need to manage an index or iterator manually.

Syntax:

~~~java
for (ElementType element : array_or_iterable) {
    // process current element
}
~~~

Example iterating over an array:

~~~java
String[] languages = {"Java", "Kotlin", "Scala"};

for (String language : languages) {
    System.out.println(language);
}
~~~

Output:

~~~text
Java
Kotlin
Scala
~~~

On each iteration, the variable **language** receives the value of the next element. When no elements remain, the loop ends.

### 5.1. Iterating over collections

Common collections such as **List**, **Set**, and **Queue** implement **Iterable**, so they can be used with enhanced for:

~~~java
List<String> students = List.of("An", "Binh", "Chi");

for (String student : students) {
    System.out.println("Student: " + student);
}
~~~

You can use **var** so the compiler infers the element type from the array or Iterable:

~~~java
var scores = List.of(8, 9, 10);

for (var score : scores) {
    System.out.println(score);
}
~~~

Use an explicit type when the data type helps readers understand the variable's purpose. Use **var** when the type is already clear from the right-hand expression and repeating the type name adds no value.

### 5.2. Iterating over a Map

**Map** does not implement **Iterable**, so it cannot be iterated directly with enhanced for. Choose the view matching the data you need to process:

- **entrySet()** when you need both keys and values.
- **keySet()** when you only need keys.
- **values()** when you only need values.

Example iterating over both keys and values:

~~~java
Map<String, Integer> scores = Map.of(
    "An", 8,
    "Binh", 9,
    "Chi", 10
);

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
~~~

If you only need the values:

~~~java
for (int score : scores.values()) {
    System.out.println(score);
}
~~~

**Map.values()** returns values of type **Integer**; the **int** variable receives the value via unboxing. If the collection contains null elements, unboxing to a primitive type can cause a **NullPointerException**. Use a reference type or check for null when the data may contain null.

### 5.3. How does enhanced for work?

Java defines enhanced for for two categories of data:

1. **Arrays**: elements are retrieved sequentially by index from the start to the end of the array.
2. **Iterable**: Java uses the object's iterator, repeatedly calling **hasNext()** and **next()** to retrieve elements.

This explains why a collection implementing **Iterable** can be traversed with enhanced for without calling the iterator manually.

Enhanced for does not directly accept a **Stream** because **Stream** does not implement **Iterable**. For stream data, use Stream API operations such as **forEach**, **map**, **filter**, or collect the results into a collection when you need to iterate with enhanced for.

### 5.4. Limitations of the element variable

The variable declared in an enhanced for loop is a local variable receiving the value of the current element. Reassigning that variable does not replace the element inside the array or collection.

~~~java
int[] numbers = {1, 2, 3};

for (int number : numbers) {
    number = 0;
}

System.out.println(Arrays.toString(numbers));
~~~

The array still contains **[1, 2, 3]**, because **number** is just a local variable receiving a copy of the primitive value.

When elements are objects, the loop variable receives a copy of the reference to the object. You can call methods that mutate the state of that object itself, but reassigning the loop variable to another object still does not replace the element in the collection.

If you need to replace elements by index in an array, use a basic **for** loop with an index. If you need to modify collection contents, use the appropriate collection API or **ListIterator** when updating at the traversal position.

### 5.5. Do not structurally modify a collection during enhanced for

Enhanced for over an **Iterable** uses an iterator. If you add or remove elements directly from the collection while iterating, the iterator of many standard collections may detect the modification and throw **ConcurrentModificationException**.

Example to avoid:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi", "Dung"));

for (String name : names) {
    if (name.startsWith("B")) {
        names.remove(name); // May throw ConcurrentModificationException
    }
}
~~~

If you want to remove elements conditionally, you can use **removeIf**:

~~~java
names.removeIf(name -> name.startsWith("B"));
~~~

Or use an explicit **Iterator** when you need control over removal during traversal:

~~~java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.startsWith("B")) {
        iterator.remove();
    }
}
~~~

Fail-fast is an error-detection mechanism in many collection iterators, not a synchronization guarantee across threads. Do not rely on the presence or absence of **ConcurrentModificationException** to coordinate concurrent access.

## 6. break and continue in loops

These two statements alter the execution flow inside a loop:

- **break** terminates the nearest enclosing loop.
- **continue** skips the remainder of the current iteration and jumps to the loop's continuation point.

### 6.1. break: terminating a loop

Example searching for a value in an array:

~~~java
int[] numbers = {4, 8, 12, 16, 20};
int target = 12;
int foundAt = -1;

for (int i = 0; i < numbers.length; i++) {
    if (numbers[i] == target) {
        foundAt = i;
        break;
    }
}

System.out.println("Found at index: " + foundAt);
~~~

When **target** is found, the **break** statement terminates the **for** loop immediately. Subsequent elements are not checked.

An unlabeled **break** statement only exits the nearest **for**, **while**, **do-while**, or **switch**. Therefore, if a loop contains a **switch**, a **break** placed inside a switch branch exits the switch, not the enclosing loop automatically.

### 6.2. continue: skipping the current iteration

Example summing only positive numbers:

~~~java
int[] values = {-2, 5, 0, 7, -1};
int sum = 0;

for (int value : values) {
    if (value <= 0) {
        continue;
    }

    sum += value;
}

System.out.println("Sum of positive numbers: " + sum);
~~~

When **value** is less than or equal to 0, **continue** skips the rest of the loop body and moves to the next element.

The continuation point depends on the loop type:

| Loop | After encountering continue |
|---|---|
| Basic **for** | Runs the update part, then checks the condition |
| **while** | Re-evaluates the condition |
| **do-while** | Checks the condition at the bottom |
| **enhanced for** | Moves to the next element |

This difference in the basic **for** loop is very important. The update part still runs when **continue** is executed. If using **while**, you must ensure state is updated yourself before returning to the condition.

Example that easily creates an infinite loop:

~~~java
int i = 0;

while (i < 5) {
    if (i == 2) {
        continue; // i is not incremented, condition stays true
    }

    i++;
}
~~~

When **i** equals 2, the program repeatedly returns to the condition without changing **i**. This can be fixed by updating before **continue** or rewriting the logic so every branch progresses toward termination.

### 6.3. Labeled break and continue

In nested loops, unlabeled **break** and **continue** only affect the innermost loop. Java allows placing a label before a statement to control an outer loop.

Example exiting both loops when an element is found:

~~~java
int[][] matrix = {
    {1, 2, 3},
    {4, 5, 6},
    {7, 8, 9}
};

int target = 5;
int rowFound = -1;
int columnFound = -1;

search:
for (int row = 0; row < matrix.length; row++) {
    for (int column = 0; column < matrix[row].length; column++) {
        if (matrix[row][column] == target) {
            rowFound = row;
            columnFound = column;
            break search;
        }
    }
}

System.out.println("Found at: " + rowFound + ", " + columnFound);
~~~

**break search** terminates the statement labeled **search**, namely the outer **for** loop. Control flow continues at the statement immediately following that loop.

**continue search** skips the remainder of the outer loop's current iteration and begins the next iteration of that loop. The target label of **continue** must refer to a loop statement (**for**, **while**, or **do-while**).

Labels are useful in certain matrix traversal or search algorithms. If the logic becomes hard to read, consider extracting the processing into a method so you can use **return** once a result is found.

## 7. Nested loops

A loop can be placed inside the body of another loop. This is commonly used for tables, matrices, element pairs, or combinations.

Example printing a multiplication table from 1 to 3:

~~~java
for (int row = 1; row <= 3; row++) {
    for (int column = 1; column <= 3; column++) {
        System.out.print(row * column + "\t");
    }

    System.out.println();
}
~~~

The outer loop selects the row. For each row, the inner loop runs across all columns. Consequently, the inner body executes 3 × 3 = 9 times.

If the outer loop runs **m** iterations and the inner loop runs **n** iterations for each outer iteration, the total number of inner body executions is typically **m × n**. With large datasets, loop nesting depth directly affects processing time.

Traversing a two-dimensional array can also use nested enhanced for loops:

~~~java
int[][] matrix = {
    {1, 2, 3},
    {4, 5, 6}
};

for (int[] row : matrix) {
    for (int value : row) {
        System.out.print(value + " ");
    }

    System.out.println();
}
~~~

In Java two-dimensional arrays, each element of the outer array is a subarray. Subarrays can have different lengths, so use **row.length** when accessing elements by index per row.

## 8. Choosing the right loop type

| Need | Recommended | Reason |
|---|---|---|
| Loop by count or index needed | Basic **for** | Initialization, condition, and update are in one place |
| Loop until state or data changes | **while** | Condition is checked before each iteration |
| Body must execute at least once | **do-while** | Condition is checked after the body |
| Process each element of an array or Iterable | **enhanced for** | No need to manage index or iterator manually |
| Need to remove elements while iterating a collection | **Iterator** or **removeIf** | Properly controls collection modification operations |
| Traverse multiple dimensions or pairs of elements | Nested loops | Each loop handles one processing dimension |

No single loop type is always the best. Choose the construct that most clearly expresses the termination condition, the data being traversed, and the update operation.

## 9. Common mistakes

| Mistake | Cause and fix |
|---|---|
| Condition uses **i <= array.length** | The last valid index is **array.length - 1**; use **i < array.length**. |
| Forgetting to update a variable in **while** | The condition may remain true forever; update state along every required path. |
| Placing a semicolon right after **while** or **for** | For example, **while (condition);** creates an empty body; use an empty statement only when truly intended. |
| Forgetting the semicolon after **do-while** condition | Syntax requires **while (condition);**. |
| Confusing **break** and **continue** | **break** terminates the loop; **continue** only skips the current iteration. |
| Using **continue** in **while** but forgetting to update the variable | May return to the condition with the same state and loop infinitely. |
| Thinking enhanced for provides an index | Enhanced for only provides elements; use basic **for** if an index is needed. |
| Using enhanced for directly on **Map** or **Stream** | **Map** and **Stream** are not **Iterable**; use **entrySet()**, **keySet()**, **values()**, or Stream API operations. |
| Reassigning the element variable expecting the collection to change | The loop variable is a local variable; use an index, iterator, or appropriate update API. |
| Adding or removing collection elements directly while enhanced for is running | The iterator may detect modification and throw **ConcurrentModificationException**; use **removeIf** or **Iterator.remove()**. |
| Using **==** to compare loop-terminating strings | **==** compares references; use **equals** or **equalsIgnoreCase** to compare string contents. |

### 9.1. Checking loop bounds

For an array with **length** elements, valid indices start at 0 and end at **length - 1**.

~~~java
int[] values = {10, 20, 30};

for (int i = 0; i < values.length; i++) {
    System.out.println(values[i]);
}
~~~

If **<** is replaced with **<=**, the loop accesses **values[values.length]**, leading to **ArrayIndexOutOfBoundsException**.

### 9.2. Checking termination conditions

When writing a loop, clearly identify:

- Which variable or state decides continuation?
- Where is that state modified?
- Is there any path that skips the update?
- Could the condition be false right from the start?
- Does the loop need to run at least once?

Answering these questions prevents most infinite loop errors and off-by-one errors.

## 10. Complete example: computing average score and finding the highest score

The example below uses a compact source file and **IO.println** available in Java 27. The program iterates through a list of scores using enhanced for, calculates the sum, counts valid scores, and finds the highest score:

~~~java
void main() {
    List<Integer> scores = List.of(8, 9, 7, 10, 6);

    int total = 0;
    int count = 0;
    int highest = Integer.MIN_VALUE;

    for (int score : scores) {
        if (score < 0 || score > 10) {
            continue;
        }

        total += score;
        count++;

        if (score > highest) {
            highest = score;
        }
    }

    if (count == 0) {
        IO.println("No valid scores.");
    } else {
        double average = (double) total / count;

        IO.println("Valid score count: " + count);
        IO.println("Average score: " + average);
        IO.println("Highest score: " + highest);
    }
}
~~~

Output:

~~~text
Valid score count: 5
Average score: 8.0
Highest score: 10
~~~

In this example, enhanced for is suitable because the program needs to process every element and does not need each score's position. **continue** skips scores outside the valid range. After the loop, the program checks the valid element count before dividing to avoid division by zero.

You can run the code above by saving it to **ScoreSummary.java** and executing:

~~~bash
java ScoreSummary.java
~~~

## 11. Key takeaways

- Basic **for** is appropriate when you need a counter, an index, or explicit initialization, condition, and update.
- **while** checks the condition before the body; the body may run zero times.
- **do-while** runs the body before checking the condition; the body always runs at least once and the statement ends with a semicolon.
- **enhanced for** traverses elements of an array or an object implementing **Iterable**.
- **Map** is not **Iterable**; use **entrySet()**, **keySet()**, or **values()** to iterate.
- Reassigning the element variable in enhanced for does not replace the element in the array or collection.
- **break** terminates the target loop; **continue** moves to the next iteration.
- In basic **for**, the update part still executes after **continue**; in **while** and **do-while**, the condition is re-evaluated according to its position.
- Nested loops are useful for multi-dimensional data, but execution count grows as the product of the loop iteration counts.
- Always define a termination condition and update state to avoid infinite loops.

## References

- [Java Language Specification, Java SE 27 — Chapter 14: Blocks, Statements, and Patterns](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html)
- [Java Language Specification, Java SE 27 — §14.12 while, §14.13 do, §14.14 for, §14.15 break, §14.16 continue](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html)
- [Dev.java — Control Flow Statements](https://dev.java/learn/language/constructs/basics/controlling-flow/)
- [Java SE 27 API — java.lang.Iterable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Iterable.html)
- [Java SE 27 API — java.util.Iterator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Iterator.html)
- [Java SE 27 API — java.util.Collection](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collection.html)
