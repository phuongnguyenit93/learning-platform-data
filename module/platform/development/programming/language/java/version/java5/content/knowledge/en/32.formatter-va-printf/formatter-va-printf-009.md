# Platform Line Separators with %n and Literal Percent Signs

## 1. Two special symbols in format strings

Java's Formatter has two conversions that take no arguments but frequently appear in messages, logs, and reports:

- **%n** inserts the line separator for the running platform.
- **%%** inserts a literal percent character (%) into the result.

Both are format specifiers parsed by Formatter, String.format(), and printf() methods. They are not Java escape sequences and do not consume any element in the argument list.

Example:

```java
String report = String.format(
        "Hoan tat: %d%%%nTrang thai: OK",
        80
);
```

The result looks like:

```text
Hoan tat: 80%
Trang thai: OK
```

In the format string above:

- %d takes one integer argument.
- %% produces a % character and takes no argument.
- %n produces the platform's line separator and takes no argument.

These APIs were introduced in Java 5 and still apply in modern Java. The JAVA_VERSION_JAVA5 module systematizes Java 5 foundations that remain practical, so this lesson focuses on portable usage, argument rules, formatting errors, and testing across multiple operating systems.

After this lesson, you will be able to:

1. Use %n to create platform-appropriate newlines.
2. Distinguish %n from \n, \r\n, and println().
3. Use %% to output a literal percent character.
4. Explain why these two conversions do not consume arguments.
5. Combine %d, %.2f, %%, and %n in a single template.
6. Understand which flags, width, and precision are allowed for each conversion.
7. Write tests independent of a specific operating system's line ending.
8. Keep format strings fixed when input data may contain % characters.

## 2. %n produces the platform's line separator

%n instructs Formatter to insert the platform-specific line separator. This is the right choice when generating text content meant for the running Java environment, such as:

- Reports displayed on the console.
- Multi-line log content.
- Status messages.
- Text file content using the operating system's line-ending convention.
- Multi-line strings generated from formatting templates.

Example:

```java
String message = String.format(
        "User: %s%nStatus: %s%nAttempts: %d",
        "alice",
        "ACTIVE",
        3
);

System.out.print(message);
```

%n is replaced with the corresponding line separator. On many Unix-like systems, the line separator is LF (\n); on Windows it is typically CRLF (\r\n). Code does not need to determine the operating system itself to produce normal line endings.

### 2.1. %n is not a newline character in every Java string

%n is only interpreted when the string passes through a formatting API. It does not automatically transform inside an ordinary Java string:

```java
System.out.println("First%nSecond");
```

The statement above prints literal %n in the content, then println() appends a line separator after the entire string. For Formatter to interpret the conversion, you must call a formatting method:

```java
System.out.printf("First%nSecond%n");
```

Or:

```java
String text = String.format("First%nSecond");
```

### 2.2. %n needs no argument

The following format string is valid even without passing arguments:

```java
String text = String.format("Header%nBody%nFooter");
```

Do not add a dummy value to reserve for %n. It is a conversion that corresponds to no argument.

### 2.3. Using System.lineSeparator() during ordinary string concatenation

If not using Formatter and needing to concatenate strings, modern Java provides System.lineSeparator():

```java
String text = "Header"
        + System.lineSeparator()
        + "Body";
```

Choose %n when writing format strings; choose System.lineSeparator() when building strings via concatenation or StringBuilder. Both express the current environment's line separator.

## 3. Distinguishing %n, \n, \r\n, and println

Different ways of creating line breaks have different semantics:

| Syntax | Meaning |
| --- | --- |
| %n in format string | Platform-specific line separator |
| \n in Java string | One LF character |
| \r in Java string | One CR character |
| \r\n in Java string | Two characters CR then LF |
| System.lineSeparator() | Platform-specific line separator |
| println() | Writes content then appends platform-specific line separator |

Example:

```java
System.out.printf("A%nB%n");
System.out.println("A");
System.out.println("B");
```

Both ways of creating content above use the environment's line separator. However, printf() is useful when you need to combine line breaks with other conversions in the same template.

Do not mechanically replace %n with \n if the goal is text output following platform conventions. Conversely, do not replace every \n in protocol data with %n: a protocol may dictate an exact line ending.

## 4. When not to use %n?

The platform line separator suits text intended for the current operating system. However, some formats or protocols specify a fixed line ending.

For example, a network protocol might require exact CRLF (\r\n). When a specification requires a specific byte sequence, produce that exact sequence instead of using %n, because the running machine's line separator may differ.

Similarly:

- Content normalized for digital signing or hashing needs a deterministic line ending.
- Golden test files may require a fixed newline.
- An exchange format with its own line-ending rules must follow the specification.
- Content sent to an external system must preserve the encoding and delimiter stipulated by the contract.

Practical rule: use %n for environment-presented text; use explicitly specified line endings for protocols, canonical formats, and data requiring byte-for-byte stability.

### 4.1. Line separator and encoding are two separate issues

%n determines the line separator character inside a string. Encoding determines how characters are converted into bytes when writing to a file or stream.

String.format() returns a String; it does not write bytes to a file by itself. When writing externally, the charset of the writer or stream must still be chosen according to requirements. Do not assume using %n has already solved encoding.

## 5. %% produces a literal percent sign

In a format string, the % character starts a format specifier. To print the percent character itself, write %%:

```java
String text = String.format("Disk usage: 75%%");
```

Result:

```text
Disk usage: 75%
```

If you write a single percent sign at the end of a template:

```java
String text = String.format("Disk usage: 75%");
```

Formatter will try to parse what follows % as a conversion, but there is no valid conversion, so the format string is invalid and an exception in the IllegalFormatException group will be thrown.

### 5.1. %% needs no argument

%% is a conversion that does not correspond to an argument. Therefore:

```java
String text = String.format("100%% complete");
```

needs no argument.

### 5.2. Percent signs in arguments do not need escaping

Only the format string is parsed by Formatter. Data passed as arguments is converted into content according to the corresponding conversion.

```java
String userValue = "Disk usage: 75%";

String text = String.format("Message: %s%n", userValue);
```

The % character in userValue is printed verbatim by %s. There is no need to change it to %%, because argument content is not re-parsed as a second format string.

### 5.3. No unintended nested formatting

Example:

```java
String input = "Progress is 75%n";

String output = String.format("Input: %s", input);
```

output contains literal 75%n. Formatter only parses the template "Input: %s"; it does not re-parse the substituted string.

This is why you should pass data as arguments rather than concatenating data into format templates.

## 6. Combining argument-taking conversions with %% and %n

A template often combines data, percent signs, and multiple lines:

```java
int completed = 18;
int total = 24;
double ratio = completed * 100.0 / total;

String report = String.format(
        "Completed: %d/%d (%.1f%%)%nRemaining: %d",
        completed,
        total,
        ratio,
        total - completed
);
```

Order analysis:

| Format specifier | Type | Takes argument? |
| --- | --- | --- |
| %d | Integer | Yes |
| %d | Integer | Yes |
| %.1f | Floating-point, one decimal place | Yes |
| %% | Literal percent sign | No |
| %n | Line separator | No |
| %d | Integer | Yes |

Only the four argument-taking conversions consume the four passed values. %% and %n do not alter the position of the next argument.

### 6.1. Example using printf directly

```java
System.out.printf(
        "Success rate: %.2f%%%n",
        98.75
);
```

%.2f formats the floating-point number with two digits after the decimal point. %% appends a percent sign. %n inserts a newline. There is only one argument, which is 98.75.

### 6.2. Example using argument index

Argument indices can be used when data needs to be referenced again:

```java
String summary = String.format(
        "Value: %1$d%%%nRepeated value: %1$d",
        42
);
```

%1$d references the first argument. %% and %n still have no argument index because they do not represent input values.

If using relative indexing with the < flag, remember this flag only applies to the previous conversion that took an argument. Do not use it to turn %% or %n into argument-taking conversions.

## 7. Rules for flags, width, and precision

The two special conversions have different rules:

| Conversion | Argument | Flags | Width | Precision |
| --- | --- | --- | --- | --- |
| %n | No | Not applicable | Not applicable | Not applicable |
| %% | No | Only - flag | Yes | Not applicable |

With %n, do not add flags, width, or precision. Forms such as %5n or %.2n are invalid and Formatter throws the corresponding exception.

With %%, width can be used to set minimum width and the - flag to left-align:

```java
System.out.printf("|%5%|%n");
System.out.printf("|%-5%|%n");
```

Sample output:

```text
|    %|
|%    |
```

- %5% right-aligns the percent sign in a field with a minimum width of 5.
- %-5% left-aligns the percent sign in a field with a minimum width of 5.
- Precision has no meaning for percent conversion.
- Flags other than - are not supported for percent conversion.

Do not confuse %5% with five percent signs. This is a format specifier with width 5.

## 8. Common exceptions

Formatter checks format string syntax and compatibility at runtime. Some errors directly related to %n and %%:

| Situation | Common exception group |
| --- | --- |
| Using standalone %, without a valid conversion | UnknownFormatConversionException |
| Passing width to %n | IllegalFormatWidthException |
| Passing precision to %n | IllegalFormatPrecisionException |
| Passing flags to %n | IllegalFormatFlagsException |
| Passing precision to %% | IllegalFormatPrecisionException |
| Using unsupported flag with %% | IllegalFormatFlagsException |
| Missing argument for conversion such as %s or %d | MissingFormatArgumentException |
| Argument type unsuitable for conversion | IllegalFormatConversionException |

Example:

```java
String.format("Progress: 80%%"); // Hợp lệ.
String.format("Line one%nLine two"); // Hợp lệ.

String.format("Progress: 80%"); // Format specifier không hoàn chỉnh.
String.format("%5n"); // Width không áp dụng cho %n.
String.format("%.2%"); // Precision không áp dụng cho %%.
```

Do not catch every IllegalFormatException and silently return the original template. Format errors are typically programming errors or template configuration errors; detect them early with tests.

## 9. Choosing the right API: printf, format, or String.format

Utility APIs share the same Formatter syntax but differ in output destination:

| API | Result |
| --- | --- |
| System.out.printf(format, args...) | Writes formatted content to console and returns PrintStream |
| PrintStream.format(format, args...) | Writes formatted content to that stream |
| String.format(format, args...) | Creates and returns String |
| Formatter.format(format, args...) | Formats into the Appendable managed by Formatter |

String creation example:

```java
String message = String.format(
        "Order: %s%nTotal: %.2f%%",
        "A-102",
        12.5
);
```

Direct write example:

```java
System.out.printf(
        "Order: %s%nTotal: %.2f%%%n",
        "A-102",
        12.5
);
```

Use String.format when needing to keep the string to pass along, test, or write to another destination. Use printf when wanting to output directly to a PrintStream.

### 9.1. Locale does not change the meaning of %n and %%

Locale can change how numbers, decimal points, and grouping separators are displayed. It does not change the meaning of %n or %%.

If logs or machine-readable output need stable number formatting, specify an explicit locale:

```java
String line = String.format(
        Locale.ROOT,
        "Rate: %.2f%%%n",
        12.5
);
```

If locale is omitted, Formatter may use the environment's default locale. This matters for numeric data; the line separator still follows the platform.

## 10. Format strings should be trusted templates

A format string is not just text; it is a template controlling how Formatter reads arguments. If external data is concatenated directly into a format string, % characters in the data can be misinterpreted as conversions.

Do not do:

```java
String userMessage = readUserMessage();
System.out.printf(userMessage);
```

Use a fixed template and pass data as an argument:

```java
String userMessage = readUserMessage();
System.out.printf("%s%n", userMessage);
```

In the correct example, every character in userMessage, including %n or %%, is printed as content of the %s argument. Formatter does not re-parse that data.

This avoids formatting errors caused by input containing percent signs, while keeping control of format specifiers in code. For sensitive data, a separate logging policy is still needed; %s does not automatically mask or sanitize content.

## 11. Portable line-ending testing

Tests should not assume every operating system uses the same line ending. Instead of hard-coding \n, compare against System.lineSeparator():

```java
String actual = String.format("First%nSecond");

String expected = "First"
        + System.lineSeparator()
        + "Second";

if (!expected.equals(actual)) {
    throw new AssertionError("Unexpected line separator");
}
```

Percent signs can also be checked:

```java
String actual = String.format(
        "Progress: %d%%%nDone",
        75
);

String expected = "Progress: 75%"
        + System.lineSeparator()
        + "Done";

if (!expected.equals(actual)) {
    throw new AssertionError("Unexpected formatted output");
}
```

These two tests simultaneously verify:

- %% does not consume an argument and produces a single percent sign.
- %n produces the environment's line separator.
- Argument-taking conversions still receive the right positions.
- Templates do not rely on hard-coded line endings.

### 11.1. Testing protocols using fixed line endings

If a test is checking a protocol that stipulates CRLF, expected must use exact \r\n per the specification. Do not replace expected with System.lineSeparator(), because doing so could mask implementation bugs that produce the wrong byte sequence.

## 12. Practical example: progress report

A function generating a batch report:

```java
String buildProgressReport(
        String jobId,
        int completed,
        int total) {

    double percentage = total == 0
            ? 100.0
            : completed * 100.0 / total;

    return String.format(
            Locale.ROOT,
            "Job: %s%nCompleted: %d/%d%nProgress: %.1f%%%n",
            jobId,
            completed,
            total,
            percentage
    );
}
```

The function uses:

- %s for the job ID.
- Two %d for counts.
- %.1f for percentage with one decimal place.
- %% to print a percent sign.
- %n to insert a platform-appropriate newline.

Note that the total == 0 condition is handled before division. That is business logic of the example, not a feature of Formatter.

### 12.1. Simple console table example

```java
System.out.printf(
        "%-12s %8s%n",
        "SERVICE",
        "SUCCESS"
);

System.out.printf(
        "%-12s %7d%%%n",
        "payment",
        99
);
```

Width and alignment apply to data conversions. %% creates a literal percent sign, while %n moves to the next line.

## 13. Common mistakes

| Mistake/misconception | Consequence | Fix |
| --- | --- | --- |
| Treating %n like a Java escape sequence | Prints literal %n if not passed through Formatter | Call format or printf |
| Using \n expecting portable line endings | Output always contains LF, even in environments with different conventions | Use %n for format strings |
| Using single % to print percent | Invalid format string | Use %% |
| Thinking %% consumes an argument | Misaligned argument list reading during code review | Remember this is a zero-argument conversion |
| Thinking %n consumes an argument | Wrong argument order in reasoning | %n takes no argument |
| Using %5n or %.2n | Exception because width/precision do not apply | Only use %n |
| Using flags other than - with %% | Exception because flag is unsupported | Use %% or %-5% when width is needed |
| Escaping % signs in argument data | Unnecessary data mutation | Pass data through %s |
| Concatenating input into format string | Input with % can break the template | Keep template fixed |
| Using %n for protocols requiring CRLF | Line ending may be wrong on other operating systems | Write exact CRLF per specification |
| Tests always comparing against \n | Tests become environment-dependent | Use System.lineSeparator() for portable output |
| Thinking %n determines encoding | Confusing line separator with charset | Choose charset separately when writing bytes |
| Not specifying locale for machine-readable numbers | Decimal/grouping separators may change | Specify Locale.ROOT or locale per contract |

## 14. Self-assessment exercises

### Exercise 1. Zero-argument conversions

How many arguments does the format string "A%nB%%" need?

**Answer:** Zero arguments needed. %n inserts a line separator and %% inserts a literal percent sign.

### Exercise 2. Combining numbers and percent

With String.format("Progress: %d%%", 75), what is the result?

**Answer:** Progress: 75%. Only %d consumes argument 75.

### Exercise 3. Percent sign in data

The argument value is the string "75%". Does it need to be changed to "75%%" before passing to %s?

**Answer:** No. Arguments formatted with %s are not re-parsed; the percent sign is preserved as-is.

### Exercise 4. Line separator

Why is String.format("A%nB") more portable than "A\nB" when generating environment-appropriate text?

**Answer:** %n uses the platform's line separator; \n is always the LF character.

### Exercise 5. Fixed protocol

A protocol requires CRLF. Should %n be used to create the delimiter?

**Answer:** No. Use exact \r\n per the specification so the byte sequence does not depend on the operating system.

### Exercise 6. Width of percent conversion

How do %5% and %-5% differ?

**Answer:** Both produce a percent sign in a field of minimum width 5; the former right-aligns, the latter left-aligns.

### Exercise 7. Width of line separator

Is %5n valid?

**Answer:** No. Width does not apply to the line separator conversion.

### Exercise 8. Data containing %n

An input containing literal "ready%nnow" is passed into String.format("Input: %s", input). Will the result have a line break?

**Answer:** No. %n inside an argument is just data; Formatter only parses the outer format string.

### Exercise 9. Testing line endings

How should tests for strings containing %n construct expected values across multiple operating systems?

**Answer:** Join lines with System.lineSeparator() or build expected using the same environment-based line-ending rule.

## 15. Production usage checklist

1. Is the format string a template controlled by the application?
2. Is every literal percent sign in the template written as %%?
3. Are %n and %% conversions accounted for as consuming zero arguments?
4. Is %n used for text following platform line endings?
5. Are fixed line endings used when required by protocols or canonical formats?
6. Are invalid width, flags, and precision avoided for %n?
7. If % sign alignment is needed, are only valid width and the - flag used?
8. Is input data passed through %s rather than concatenated into the template?
9. Is Locale specified if number formatting must be stable?
10. Do tests avoid hard-coding \n when expecting environment-specific line separators?
11. Is charset configured separately when writing files or sending bytes?
12. Do critical format templates have tests for argument counts and exact output?

## 16. References

- [Java SE 25 API — Formatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html): format specifier syntax, percent conversion, line separator conversion, flags, width, precision, and exceptions.
- [Java SE 25 API — String.format](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#format(java.lang.String,java.lang.Object...)): creating strings using format strings.
- [Java SE 25 API — PrintStream.printf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintStream.html#printf(java.lang.String,java.lang.Object...)): outputting content using Formatter syntax.
- [Java SE 25 API — System.lineSeparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#lineSeparator()): the operating system's line separator.
- [Java SE 25 API — IllegalFormatException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IllegalFormatException.html): exception group when format string or arguments are invalid.

**Takeaway:** %n produces the platform-specific line separator; %% produces a literal percent sign. Neither consumes arguments. Use %n for environment-presented text, use fixed line endings when protocol specifications require them, and always keep format templates trusted so data containing % characters is printed as data rather than interpreted as conversions.
